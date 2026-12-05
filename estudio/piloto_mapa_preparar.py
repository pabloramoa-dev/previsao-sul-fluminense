"""Pilot only: original SulFlu studio, official IBGE geometry, live forecast."""
import json, math, sys, html
from pathlib import Path
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import requests
from coletar_tempo import CIDADES, ANGRA_DOS_REIS, buscar, montar, validar

ROOT=Path(__file__).resolve().parent
REG=ROOT/"hyperframes"
ALL=CIDADES+[ANGRA_DOS_REIS]
COORD={n:(lo,la) for n,la,lo in ALL}
GROUPS=[["Itatiaia","Resende","Porto Real","Quatis"],["Barra Mansa","Volta Redonda","Pinheiral"],["Barra do Piraí","Piraí","Rio Claro"],["Angra dos Reis"]]

def get(url, **kwargs):
    r=requests.get(url,timeout=60,**kwargs); r.raise_for_status(); return r.json()

def setup():
    today=datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    if today != date(2026,12,5): raise RuntimeError("Piloto datado: nao gerar previsao de datas diferentes")
    raw=buscar(ALL,dias=3,hoje=today)
    for r in raw:
        if any(x is None for x in r["daily"]["precipitation_sum"][:2]):
            raise ValueError("Precipitacao ausente")
    for i,n in enumerate(["sabado","domingo"]):
        d=montar(ALL,raw,i); validar(d,ALL,today+timedelta(days=i))
        (ROOT.parent/"saida"/(n+".json")).write_text(json.dumps(d,ensure_ascii=False))
    names=get("https://servicodados.ibge.gov.br/api/v1/localidades/estados/33/municipios")
    ids={str(m["id"]):m["nome"] for m in names}
    shapes=get("https://servicodados.ibge.gov.br/api/v3/malhas/estados/33",params={"formato":"application/vnd.geo+json","qualidade":"intermediaria","intrarregiao":"municipio"})
    polygons={}
    for f in shapes["features"]:
        n=ids.get(str(f["properties"].get("codarea") or f["properties"].get("CD_MUN")))
        if n not in COORD: continue
        g=f["geometry"]
        polygons[n]=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]]
    if set(polygons)!=set(COORD): raise RuntimeError("Malha IBGE incompleta: "+str(set(COORD)-set(polygons)))
    (REG/"mapa_municipios.json").write_text(json.dumps(polygons,ensure_ascii=False))
    p=REG/"compor.py"; s=p.read_text()
    s=s.replace('def cena_frase(p, cena, bat):','def cena_frase_original(p, cena, bat):',1)
    needle='FAB = {'
    s=s.replace(needle,'from mapa_piloto import cena_mapa as cena_frase\n\n'+needle,1)
    s=s.replace('TEMPO NO SUL FLUMINENSE','SUL FLUMINENSE').replace('AMANHÃ NO SUL FLUMINENSE','SUL FLUMINENSE')
    s=s.replace('  tl.fromTo(trilho, {{ x: 0 }}, {{ x: -trilho.scrollWidth / 2, duration: D.dur, ease: "none" }}, 0);','  tl.fromTo(trilho, {{ x: 0 }}, {{ x: -Math.min(trilho.scrollWidth / 2, D.dur * 32), duration: D.dur, ease: "none" }}, 0);')
    # Timeline-driven weather particles, not a radar observation.
    needle='        if (k + 1 < c.batidas.length) tl.to(el,'
    s=s.replace(needle,'        var chuva = el.querySelector(".wm-rain"); if (chuva) tl.fromTo(chuva, {{ x: 0, y: -35 }}, {{ x: -24, y: 55, duration: Math.max(0.3,sai-b.ini), ease: "none" }}, b.ini);\n'+needle,1)
    p.write_text(s)

if __name__=="__main__": setup()
