# -*- coding: utf-8 -*-
"""Pagina /videos: lista privada dos videos de seguidores, para o Pablo decidir.

So abre com a senha da variavel VIDEOS_SENHA (12+ caracteres) no Render. Sem a
variavel, a pagina fica desligada. Os botoes apenas organizam a lista.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import os

from flask import Blueprint, Response, abort, redirect, render_template_string, request

import radar
import videos

painel = Blueprint("videos_painel", __name__)
BRT = timezone(timedelta(hours=-3))
MIN_SENHA = 12

_PAGINA = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>Vídeos dos seguidores</title><style>
body{font:17px/1.45 system-ui,sans-serif;margin:0 auto;max-width:640px;padding:16px;background:#f3f5f8;color:#17202b}
h1{font-size:24px}article{background:#fff;border-radius:12px;padding:16px;margin:16px 0}
h2{font-size:19px;margin:0 0 4px}ul{list-style:none;padding:0;margin:12px 0}
.fala{white-space:pre-wrap;overflow-wrap:anywhere;border-top:1px solid #d9dfe7;padding-top:10px}
textarea{width:100%;box-sizing:border-box;font:inherit;height:190px;border:1px solid #aab4c0;border-radius:8px;padding:10px}
a.v,button{display:inline-block;font:inherit;font-weight:600;padding:11px 16px;border-radius:8px;border:0;margin:8px 6px 0 0;text-decoration:none;background:#1257a8;color:#fff}
button.n{background:#e4e8ee;color:#17202b}form{display:inline}.aviso{background:#fff3cd;padding:12px;border-radius:8px}
</style></head><body><h1>Vídeos dos seguidores ({{ itens|length }})</h1>
{% if memoria %}<p class="aviso">Sem banco de dados: esta lista some se o robô reiniciar. Os vídeos continuam no direct.</p>{% endif %}
<p>Antes de publicar, confira se o vídeo é de hoje, se é daquele lugar e se não mostra vítima, rosto ou placa.</p>
{% for d in itens %}<article><h2>{{ rotulos[d.status] }}</h2>
<div>{{ '@' + d.username if d.username else 'Nome não informado' }} · chegou {{ d.chegou }}</div><ul>
<li>{{ '✅' if d.autorizado else '❌' }} Autorizou publicar</li>
<li>{{ '✅ Diz que gravou' if d.autoria else ('❌ Gravado por outra pessoa' if d.autoria is false else '❓ Não disse se gravou') }}</li>
<li>📍 {{ d.local or 'Local não reconhecido, veja a resposta' }}</li>
<li>👤 {{ 'Quer crédito' if d.credito else ('Não quer crédito' if d.credito is false else 'Não disse se quer crédito') }}</li></ul>
<div class="fala">{{ d.texto or 'Ainda não respondeu.' }}</div>
{% for u in d.links %}<a class="v" href="{{ u }}" target="_blank" rel="noreferrer noopener">Ver vídeo {{ loop.index }}</a>{% endfor %}
<p>Se o link tiver expirado, abra o vídeo no direct.</p>
{% if d.status == 'pronto' %}<label>Legenda<textarea>{{ d.legenda }}</textarea></label>{% endif %}
<form method="post" action="/videos/{{ d.id }}"><input type="hidden" name="chave" value="{{ chave }}">
{% if d.status == 'pronto' %}<button name="status" value="publicado">Já publiquei</button>{% endif %}
<button class="n" name="status" value="descartado">Tirar da lista</button></form></article>
{% else %}<p>Nenhum vídeo esperando.</p>{% endfor %}</body></html>"""

_ROTULOS = {
    videos.PRONTO: "✅ Pronto para você assistir",
    videos.ABERTO: "⏳ Faltam respostas",
    videos.TERCEIROS: "🚫 Não publicar: falta o autor",
}


def _senha() -> str:
    senha = os.environ.get("VIDEOS_SENHA", "")
    return senha if len(senha) >= MIN_SENHA else ""


def _chave() -> str:
    return hmac.new(_senha().encode(), b"painel-videos", hashlib.sha256).hexdigest()


@painel.before_request
def _exigir_senha():
    senha = _senha()
    if not senha:
        abort(404)
    auth = request.authorization
    if not auth or not hmac.compare_digest((auth.password or "").encode(), senha.encode()):
        return Response("Senha necessária.", 401,
                        {"WWW-Authenticate": 'Basic realm="Videos", charset="UTF-8"'})
    return None


@painel.after_request
def _sem_cache(resposta):
    resposta.headers["Cache-Control"] = "no-store"
    resposta.headers["X-Frame-Options"] = "DENY"
    return resposta


@painel.get("/videos")
def lista():
    itens = []
    for d in videos.listar():
        chegou = datetime.fromisoformat(d["criado"]).astimezone(BRT)
        itens.append({**d, "chegou": chegou.strftime("%d/%m às %H:%M"),
                      "legenda": videos.legenda(d),
                      "links": [u for v in d["videos"] for u in v["urls"]
                                if u.startswith("https://")]})
    ordem = [videos.PRONTO, videos.ABERTO, videos.TERCEIROS]
    itens.sort(key=lambda d: ordem.index(d["status"]))
    return render_template_string(_PAGINA, itens=itens, rotulos=_ROTULOS,
                                  chave=_chave(), memoria=not radar._DB_OK)


@painel.post("/videos/<doc_id>")
def marcar(doc_id: str):
    if not hmac.compare_digest(request.form.get("chave", "").encode(), _chave().encode()):
        abort(403)
    if not videos.marcar(doc_id, request.form.get("status", "")):
        abort(404)
    return redirect("/videos", code=303)
