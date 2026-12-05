"""Pilot only: original SulFlu studio, official IBGE geometry, live forecast."""
import json, math, sys, html
from pathlib import Path
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
import requests, urllib.error
from coletar_tempo import _url_openmeteo, _met_wmo, condicao, MET_API, MET_UA
from coletar_tempo import CIDADES, ANGRA_DOS_REIS, buscar, montar, validar

ROOT=Path(__file__).resolve().parent
REG=ROOT/"hyperframes"
ALL=CIDADES+[ANGRA_DOS_REIS]
COORD={n:(lo,la) for n,la,lo in ALL}
GROUPS=[["Itatiaia","Resende","Porto Real","Quatis"],["Barra Mansa","Volta Redonda","Pinheiral"],["Barra do Piraí","Piraí","Rio Claro"],["Angra dos Reis"]]

def get(url, **kwargs):
    r=requests.get(url,timeout=60,**kwargs); r.raise_for_status(); return r.json()

def coletar_dois_dias(today):
    tz=ZoneInfo("America/Sao_Paulo")
    # One request only; if rate limited use an independent weather service.
    try:
        r=requests.get(_url_openmeteo(ALL,2),timeout=35)
        r.raise_for_status()
        raw=r.json()
        if not isinstance(raw,list) or len(raw)!=len(ALL): raise ValueError("Open-Meteo incompleto")
        for x in raw:
            x["fonte"]="open-meteo"
            for k in ("precipitation_sum","temperature_2m_max","temperature_2m_min","weather_code"):
                if len(x["daily"][k])<2 or any(v is None for v in x["daily"][k][:2]): raise ValueError(k)
        result=[montar(ALL,raw,i) for i in range(2)]
        for i,d in enumerate(result): validar(d,ALL,today+timedelta(days=i))
        return result
    except (Exception,SystemExit) as exc:
        print("Open-Meteo indisponivel; usando MET Norway:",exc,flush=True)
    # MET cannot reconstruct earlier Saturday hours. Use a common, explicit
    # remaining-day interval, never describe it as a full-day forecast.
    series={}
    for n,la,lo in ALL:
        obj=get(MET_API,params={"lat":round(la,4),"lon":round(lo,4)},headers={"User-Agent":MET_UA})
        prop=obj["properties"]
        updated=datetime.fromisoformat(prop["meta"]["updated_at"].replace("Z","+00:00"))
        if datetime.now(updated.tzinfo)-updated>timedelta(hours=12): raise ValueError("MET desatualizado "+n)
        rows={}
        for point in prop["timeseries"]:
            t=datetime.fromisoformat(point["time"].replace("Z","+00:00")).astimezone(tz)
            data=point["data"]
            detail=data.get("next_1_hours",{}).get("details",{})
            inst=data.get("instant",{}).get("details",{})
            if detail.get("precipitation_amount") is not None and inst.get("air_temperature") is not None:
                rows[t]=(data,detail,inst)
        series[n]=rows
    common=set.intersection(*(set(v) for v in series.values()))
    now=datetime.now(tz).replace(minute=0,second=0,microsecond=0)
    out=[]
    for i in range(2):
        day=today+timedelta(days=i)
        start=datetime.combine(day,datetime.min.time(),tzinfo=tz)
        end=start+timedelta(days=1)
        expected=[start+timedelta(hours=h) for h in range(24) if start+timedelta(hours=h)>=now]
        times=sorted(set(expected)&common)
        if i==0:
            # Upstream may begin at the next hour. Require contiguous coverage
            # to midnight, with at most one missing leading hour.
            if not times or times[-1]+timedelta(hours=1)!=end or times!=expected[len(expected)-len(times):] or len(expected)-len(times)>1: raise ValueError("MET sem cobertura comum para o restante de sabado")
        elif len(times)!=24: raise ValueError("MET sem 24 horas de domingo")
        cs=[]
        for n,_,_ in ALL:
            rows=[series[n][t] for t in times]
            temps=[a[2]["air_temperature"] for a in rows]
            mm=round(sum(a[1]["precipitation_amount"] for a in rows),1)
            code=_met_wmo([a[0]["next_1_hours"].get("summary",{}).get("symbol_code","") for a in rows],mm)
            gusts=[a[2]["wind_speed_of_gust"]*3.6 for a in rows if a[2].get("wind_speed_of_gust") is not None]
            cs.append(dict(nome=n,min=round(min(temps)),max=round(max(temps)),chuva_mm=mm,cond=condicao(code,min(temps)),wmo=code,rajada_kmh=round(max(gusts)) if gusts else None))
        d=dict(data=day.isoformat(),cidades=cs,fonte="met.no",periodo=("restante do dia a partir das %02dh"%times[0].hour if i==0 else "dia inteiro"),parcial=i==0,hora_inicio=times[0].hour)
        validar(d,ALL,day)
        out.append(d)
    return out

def setup():
    today=datetime.now(ZoneInfo("America/Sao_Paulo")).date()
    if today != date(2026,12,5): raise RuntimeError("Piloto datado: nao gerar previsao de datas diferentes")
    for n,d in zip(["sabado","domingo"],coletar_dois_dias(today)):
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
    for cod,n in ids.items():
        if n in COORD and n not in polygons:
            geo=get("https://servicodados.ibge.gov.br/api/v3/malhas/municipios/"+cod,params={"formato":"application/vnd.geo+json","qualidade":"intermediaria"})
            multi=[]
            for f in geo["features"]:
                g=f["geometry"]; multi.extend(g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]])
            if multi: polygons[n]=multi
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
