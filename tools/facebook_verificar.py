"""Diagnóstico do token da Página do Facebook — NÃO publica nada.

Confere: token de PÁGINA, da Página certa (FACEBOOK_PAGE_ID e nome/usuário),
validade, expiração, permissões e leitura das bordas de Reels e Stories.
Nenhum token é impresso; só tipo, validade, escopos e IDs públicos.
"""
from __future__ import annotations

import datetime as dt
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import facebook_publicar as fb  # noqa: E402

NECESSARIAS = {"pages_manage_posts", "pages_read_engagement", "pages_show_list"}


def main() -> int:
    resumo = Path(os.environ.get("GITHUB_STEP_SUMMARY") or os.devnull)
    if not os.environ.get("FACEBOOK_PAGE_ID") or not os.environ.get("FACEBOOK_PAGE_ACCESS_TOKEN"):
        msg = "Facebook ainda não configurado (secrets FACEBOOK_PAGE_ID/FACEBOOK_PAGE_ACCESS_TOKEN ausentes)."
        print(msg)
        with resumo.open("a", encoding="utf-8") as s:
            s.write(f"### Facebook\n{msg}\n")
        return 0

    erros: list[str] = []
    avisos: list[str] = []
    try:
        cfg = fb.Config()
        cli = fb.Client(cfg)
        page = cli.verify_destination()
    except fb.FacebookError as exc:
        # Diagnóstico sem credenciais: só o tipo do token e o ID/nome do dono.
        dono = ""
        try:
            c = fb.Client(fb.Config())
            me = c.get("me", fields="id,name")
            d = c.get("debug_token", input_token=c.cfg.token).get("data", {})
            dono = (f" | token tipo={d.get('type')}, dono={me.get('name')!r} (id {me.get('id')}),"
                    f" esperado id {c.cfg.page_id}")
        except Exception:  # noqa: BLE001
            pass
        msg = fb._redact(str(exc)) + dono
        print("PROBLEMA:", msg)
        with resumo.open("a", encoding="utf-8") as s:
            s.write(f"### Facebook\n**Problema:** {msg}\n")
        return 1

    dbg = cli.get("debug_token", input_token=cfg.token).get("data", {})
    tipo = dbg.get("type")
    escopos = set(dbg.get("scopes") or [])
    exp = int(dbg.get("expires_at") or 0)
    dados_exp = int(dbg.get("data_access_expires_at") or 0)

    def quando(ts: int) -> str:
        return "nunca" if not ts else dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if not dbg.get("is_valid"):
        erros.append("token inválido")
    if tipo != "PAGE":
        erros.append(f"o token não é de Página (tipo={tipo})")
    if str(dbg.get("profile_id") or page.get("id")) != cfg.page_id:
        erros.append("o token não pertence a FACEBOOK_PAGE_ID")
    falta = NECESSARIAS - escopos
    if falta:
        erros.append("faltam permissões: " + ", ".join(sorted(falta)))
    agora = dt.datetime.now(dt.timezone.utc).timestamp()
    if exp and exp - agora < 7 * 86400:
        erros.append(f"o token expira em {quando(exp)}")
    elif exp:
        avisos.append(f"o token expira em {quando(exp)} (prefira o token de Página que não expira)")
    if dados_exp and dados_exp - agora < 14 * 86400:
        avisos.append(f"o acesso a dados expira em {quando(dados_exp)}")

    bordas = {}
    for borda in ("video_reels", "stories"):
        try:
            cli.get(f"{cfg.page_id}/{borda}", limit=1)
            bordas[borda] = "ok"
        except fb.FacebookError as exc:
            bordas[borda] = f"erro ({exc.kind})"
            (erros if borda == "video_reels" else avisos).append(f"leitura de {borda}: {exc.kind}")

    linhas = [
        f"### Facebook: {page.get('name')} (id {page.get('id')})",
        f"- tipo do token: `{tipo}`; válido: {bool(dbg.get('is_valid'))}",
        f"- expira: {quando(exp)}; acesso a dados até: {quando(dados_exp)}",
        f"- permissões: {', '.join(sorted(escopos)) or '—'}",
        f"- bordas: video_reels={bordas['video_reels']}, stories={bordas['stories']}",
        f"- versão da API: {cfg.version}",
    ]
    linhas += [f"- aviso: {a}" for a in avisos]
    linhas.append("\n**Tudo certo — nada foi publicado.**" if not erros else "\n**Problemas:** " + "; ".join(erros))
    texto = "\n".join(linhas)
    print(texto)
    with resumo.open("a", encoding="utf-8") as s:
        s.write(texto + "\n")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
