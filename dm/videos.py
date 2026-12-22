# -*- coding: utf-8 -*-
"""Videos enviados por seguidores na DM: pede os dados e monta a lista do Pablo.

NADA e publicado por aqui. O robo so pergunta e organiza; quem assiste, confere
e publica e o Pablo, pela pagina /videos (ver videos_painel.py).

Um "envio" junta os videos que a pessoa mandou em sequencia e as respostas dela.
Usa o mesmo Postgres do radar; sem banco, cai para a memoria (a lista some se o
servico reiniciar, mas os videos continuam no direct do Instagram).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import re
import threading
import unicodedata
import uuid

import radar
from dm_bairro import BAIRROS, CIDADES

JANELA_CONVERSA = timedelta(minutes=60)   # respostas livres viram dados do video
JANELA_AUTORIZACAO = timedelta(hours=24)  # depois disso, so "autorizo" conta
RETENCAO = timedelta(days=30)
MAX_LEMBRETES = 2

ABERTO, PRONTO, TERCEIROS = "aberto", "pronto", "terceiros"
PUBLICADO, DESCARTADO = "publicado", "descartado"

MSG_RECEBIDO = (
    "Recebemos seu vídeo, obrigado! 🎥⛈️\n"
    "Se houver risco aí, saia do local e ligue 199 (Defesa Civil) ou 193 (Bombeiros).\n\n"
    "Para a gente poder publicar, responda:\n"
    "📍 bairro e cidade\n"
    "🕐 dia e horário da gravação\n"
    "🎥 foi você que gravou?\n"
    "✅ \"Autorizo publicar\"\n"
    "👤 quer crédito com seu @?")
MSG_PRONTO = (
    "✅ Anotado, obrigado! Nossa equipe vai assistir e conferir antes de publicar. "
    "Se mudar de ideia, responda NÃO AUTORIZO.")
MSG_RECUSA = "Tudo bem! Seu vídeo não será publicado e saiu da nossa lista. Obrigado por avisar. 💙"
MSG_TERCEIROS = (
    "Obrigado por avisar! Só podemos publicar com a autorização de quem gravou. "
    "Se puder, peça para a pessoa mandar o vídeo direto aqui no nosso direct. 🎥")

_LOCK = threading.RLock()
_MEMORIA: dict[str, dict] = {}
_TABELA_OK = False


# ------------------------------------------------------------ interpretacao

def _norm(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(re.sub(r"[^a-z0-9@:?\s]", " ", texto.lower()).split())


def autorizacao(texto: str) -> bool | None:
    """True = autorizou, False = recusou, None = nao falou disso."""
    n = _norm(texto)
    if re.search(r"\b(?:nao|nem)\s+(?:(?:eu|te|lhe|voces?|mais)\s+)?"
                 r"(?:autorizo|autorizad[oa]|pode[m]?|publi\w+|post[ea]\w*|quero\s+que)\b", n):
        return False
    if re.search(r"\bautorizo\b|\bautorizad[oa]\b", n):
        return True
    if re.search(r"\bpodem?\s+(?:sim\s+)?(?:publicar|postar|usar|divulgar)\b(?!.*\?)", n):
        return True
    return None


def autoria(texto: str) -> bool | None:
    n = _norm(texto)
    if re.search(r"\bnao\s+(?:fui|foi)\b|\bnao\s+(?:eu\s+)?gravei\b|\brecebi\b"
                 r"|\bmandaram\b|\bme\s+enviaram\b|\b(?:grupo|vizinh[oa]|amig[oa])\b", n):
        return False
    if re.search(r"\bfui\s+eu\b|\bgravei\b|\bfilmei\b|\beu\s+que\b|\bsim\b", n):
        return True
    return None


def horario(texto: str) -> bool:
    return bool(re.search(
        r"\b\d{1,2}\s*(?:h|hs|hrs|horas?)(?:\s*\d{2})?\b|\b\d{1,2}h\d{2}\b|\b\d{1,2}:\d{2}\b"
        r"|\b(?:agora|ontem|meio dia|meia noite)\b", _norm(texto)))


def credito(texto: str) -> bool | None:
    n = _norm(texto)
    if re.search(r"\b(?:sem|nao\s+(?:quero|precisa)(?:\s+de)?)\s+(?:o\s+)?credito\b|\banonim[oa]\b", n):
        return False
    if re.search(r"\bcredito\b|@\w", n):
        return True
    return None


def _tem(nome: str, texto: str) -> bool:
    return re.search(rf"\b{re.escape(nome)}\b", texto) is not None


def local(texto: str) -> str | None:
    """'Retiro, Volta Redonda' a partir de uma frase inteira. Sem aproximacao:
    um palpite errado de cidade iria parar na legenda."""
    n = _norm(texto)
    cidades = sorted((c for c in CIDADES if _tem(_norm(c), n)), key=len, reverse=True)
    cidade = cidades[0] if cidades else None
    resto = n.replace(_norm(cidade), " ") if cidade else n
    achados = [(b, c) for c, lista in BAIRROS.items() if cidade in (None, c)
               for b in lista if len(b) >= 4 and _tem(_norm(b), resto)]
    if achados:
        maior = max(len(b) for b, _ in achados)
        achados = [(b, c) for b, c in achados if len(b) == maior]
        if len(achados) == 1:
            return f"{achados[0][0]}, {achados[0][1]}"
    return cidade


# ------------------------------------------------------------ armazenamento

def _agora() -> datetime:
    return datetime.now(timezone.utc)


def _banco() -> bool:
    global _TABELA_OK
    if not (radar._DB_OK or radar.inicializar()):
        return False
    if not _TABELA_OK:
        with radar._conectar() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS videos_dm (
                id TEXT PRIMARY KEY,
                doc TEXT NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )""")
        _TABELA_OK = True
    return True


def _todos() -> list[dict]:
    limite = _agora() - RETENCAO
    docs = {k: d for k, d in _MEMORIA.items() if _data(d, "criado") >= limite}
    try:
        if _banco():
            with radar._conectar() as con:
                linhas = con.execute("SELECT doc FROM videos_dm").fetchall()
            for (bruto,) in linhas:
                d = json.loads(bruto)
                if _data(d, "criado") >= limite:
                    docs.setdefault(d["id"], d)
    except Exception as exc:
        print(f"[videos] falha ao ler; usando memoria: {exc}")
    return sorted(docs.values(), key=lambda d: d["criado"], reverse=True)


def _salvar(doc: dict) -> None:
    doc["atualizado"] = _agora().isoformat()
    try:
        if _banco():
            with radar._conectar() as con:
                con.execute(
                    """INSERT INTO videos_dm(id,doc) VALUES (%s,%s)
                       ON CONFLICT(id) DO UPDATE SET doc=EXCLUDED.doc, updated_at=NOW()""",
                    (doc["id"], json.dumps(doc, ensure_ascii=False)))
                con.execute("DELETE FROM videos_dm WHERE updated_at < %s",
                            (_agora() - RETENCAO,))
            _MEMORIA.pop(doc["id"], None)
            return
    except Exception as exc:
        print(f"[videos] falha ao gravar; usando memoria: {exc}")
    _MEMORIA[doc["id"]] = doc


def _apagar(doc: dict) -> None:
    _MEMORIA.pop(doc["id"], None)
    try:
        if _banco():
            with radar._conectar() as con:
                con.execute("DELETE FROM videos_dm WHERE id=%s", (doc["id"],))
    except Exception as exc:
        print(f"[videos] falha ao apagar: {exc}")


def _data(doc: dict, campo: str) -> datetime:
    return datetime.fromisoformat(doc[campo])


def _do_usuario(uid: str) -> list[dict]:
    dono = radar._hash(uid)
    return [d for d in _todos() if d["dono"] == dono
            and d["status"] in {ABERTO, PRONTO, TERCEIROS}]


# ------------------------------------------------------------ fluxo da DM

def urls_de_video(mensagem: dict) -> list[str]:
    """So video gravado/enviado; Reels compartilhados de outros perfis nao."""
    return [str((a.get("payload") or {}).get("url") or "")
            for a in mensagem.get("attachments") or [] if a.get("type") == "video"]


def receber_video(uid: str, mid: str, urls: list[str], username: str = "") -> str | None:
    """Guarda o video. Devolve a mensagem a enviar, ou None se ja perguntou."""
    if not radar.marcar_evento(f"video:{mid}"):
        return None
    with _LOCK:
        for doc in _do_usuario(uid):
            # Autorizacao dada vale so para os videos que vieram antes dela.
            if (doc["status"] == ABERTO and not doc["autorizado"]
                    and _agora() - _data(doc, "atualizado") < JANELA_CONVERSA):
                doc["videos"].append({"mid": mid, "urls": urls})
                _salvar(doc)
                return None
        _salvar({
            "id": uuid.uuid4().hex, "dono": radar._hash(uid), "username": username,
            "criado": _agora().isoformat(), "status": ABERTO,
            "videos": [{"mid": mid, "urls": urls}], "texto": "", "local": None,
            "horario": False, "autoria": None, "autorizado": False,
            "credito": None, "lembretes": 0,
        })
        return MSG_RECEBIDO


def receber_texto(uid: str, mid: str, texto: str) -> str | None:
    """Trata a resposta de quem mandou video. None = nao e sobre o video."""
    with _LOCK:
        docs = _do_usuario(uid)
        if not docs:
            return None
        decisao = autorizacao(texto)
        recentes = [d for d in docs
                    if _agora() - _data(d, "atualizado") < JANELA_AUTORIZACAO]

        # A desistencia vale sempre, inclusive depois de pronto.
        if decisao is False:
            radar.marcar_evento(f"videotexto:{mid}")
            for doc in docs:
                _apagar(doc)
            return MSG_RECUSA

        doc = next((d for d in recentes if d["status"] == ABERTO), None)
        if doc is None:
            return None
        na_conversa = _agora() - _data(doc, "atualizado") < JANELA_CONVERSA
        if decisao is None and (not na_conversa or doc["lembretes"] >= MAX_LEMBRETES):
            return None
        if not radar.marcar_evento(f"videotexto:{mid}"):
            return ""

        doc["texto"] = (doc["texto"] + "\n" + texto).strip()[-2000:]
        doc["local"] = local(doc["texto"]) or doc["local"]
        doc["horario"] = doc["horario"] or horario(texto)
        doc["autorizado"] = doc["autorizado"] or decisao is True
        for campo, leitura in (("autoria", autoria(texto)), ("credito", credito(texto))):
            if leitura is not None:
                doc[campo] = leitura

        if doc["autoria"] is False:
            doc["status"] = TERCEIROS
            _salvar(doc)
            return MSG_TERCEIROS

        falta = _faltando(doc)
        if not falta:
            doc["status"] = PRONTO
            _salvar(doc)
            return MSG_PRONTO
        doc["lembretes"] += 1
        _salvar(doc)
        return "Obrigado! Só falta:\n" + "\n".join(falta)


def _faltando(doc: dict) -> list[str]:
    falta = []
    if not doc["local"]:
        falta.append("📍 bairro e cidade")
    if not doc["horario"]:
        falta.append("🕐 horário da gravação")
    if doc["autoria"] is None:
        falta.append("🎥 foi você que gravou?")
    if not doc["autorizado"]:
        falta.append("✅ escrever \"Autorizo publicar\"")
    return falta


def mensagem_apagada(uid: str, mid: str) -> None:
    """A pessoa cancelou o envio no Instagram: o video sai da lista tambem."""
    with _LOCK:
        for doc in _do_usuario(uid):
            resto = [v for v in doc["videos"] if v["mid"] != mid]
            if len(resto) == len(doc["videos"]):
                continue
            if resto:
                doc["videos"] = resto
                _salvar(doc)
            else:
                _apagar(doc)


# ------------------------------------------------------------ lista do Pablo

def listar() -> list[dict]:
    with _LOCK:
        return [d for d in _todos() if d["status"] not in {PUBLICADO, DESCARTADO}]


def marcar(doc_id: str, status: str) -> bool:
    if status not in {PUBLICADO, DESCARTADO}:
        return False
    with _LOCK:
        doc = next((d for d in _todos() if d["id"] == doc_id), None)
        if not doc:
            return False
        doc["status"] = status
        _salvar(doc)
        return True


def legenda(doc: dict) -> str:
    credito_txt = (f"🎥 Vídeo enviado por @{doc['username']}"
                   if doc["credito"] and doc["username"] else "🎥 Vídeo enviado por seguidor")
    return (f"⛈️ Temporal em {doc['local'] or '[BAIRRO, CIDADE]'}, [DIA] por volta das [HORA].\n"
            f"{credito_txt}\n\n"
            "Como está aí na sua região? Conta nos comentários 👇\n"
            "⚠️ Emergência: 199 (Defesa Civil) ou 193 (Bombeiros)")
