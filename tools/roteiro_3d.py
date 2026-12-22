"""Exporta as falas do alerta para o vídeo 3D da rede (previsao-modelo, ação alerta-3d).

Falas e legenda são as do próprio estúdio (estudio/alerta_regional.py). Sem
aviso oficial, o vídeo e a capa dizem "RISCO PREVISTO", nunca uma cor de alerta.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "estudio")]
OUT = Path("saida/alertas")


def montar(rel, legenda, batidas):
    e, oficial = rel["eventos"][0], str(rel.get("modo", "")).startswith("aviso_oficial_")
    beats = [dict(b, dados=dict(b.get("dados") or {})) for b in batidas]
    r = {"oficial": oficial, "legenda": legenda, "beats": beats,
         "validade": min(x["fim"] for x in rel["eventos"]) if oficial else e["fim"]}
    if not oficial:
        from alerta_regional import NOMES
        ini, fim = (datetime.fromisoformat(e[k]) for k in ("inicio", "fim"))
        titulo = NOMES[e["tipo"]].upper()
        base = {"titulo": titulo, "detalhe": e["local"], "janela": f"De {ini:%d/%m} {ini.hour}h até {fim:%d/%m} {fim.hour}h"}
        beats[0]["dados"] = base
        beats[1]["dados"] = dict(base, detalhe=f"{e['valor']:g} {e['unidade']}" if e["tipo"] in ("chuva", "vento") else e["local"])
        from fontes_reserva import rotulo_modelos
        r.update(titulo=titulo, fonte=rotulo_modelos())
    return r


def main():
    from tools.alerta_14h import validar
    from alerta_regional import preparar_boletim
    rel = json.loads((OUT / "consulta.json").read_text(encoding="utf-8"))
    validar(rel)
    _, _, batidas = preparar_boletim(rel, "bia", OUT)
    r = montar(rel, (OUT / "LEGENDA.txt").read_text(encoding="utf-8"), batidas)
    (OUT / "roteiro_3d.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    avisos = rel.get("avisos_oficiais_correspondentes") or [] if r["oficial"] else []
    (OUT / "consulta_3d.json").write_text(json.dumps({"avisos_oficiais": avisos}, ensure_ascii=False), encoding="utf-8")
    print("roteiro 3D:", len(r["beats"]), "falas | oficial:", r["oficial"])


if __name__ == "__main__":
    main()
