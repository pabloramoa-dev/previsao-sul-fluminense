"""Map graphics for original HyperFrames scenes. Forecast, never official alert."""
import json, math, html
from pathlib import Path
from coletar_tempo import CIDADES, ANGRA_DOS_REIS
from num2words import num2words
COORD={n:(lo,la) for n,la,lo in CIDADES+[ANGRA_DOS_REIS]}
GROUPS=[["Itatiaia","Resende","Porto Real","Quatis"],["Barra Mansa","Volta Redonda","Pinheiral"],["Barra do Piraí","Piraí","Rio Claro"],["Angra dos Reis"]]
def words(v): return num2words(round(v),lang="pt_BR")
def preparar_boletim(dia,personagem,destino):
    cs=dia["cidades"]; by={c["nome"]:c for c in cs}
    dia_nome="Sábado" if personagem=="bira" else "Domingo"
    dia_curto=dia["data"][8:10]+"/"+dia["data"][5:7]
    periodo=dia.get("periodo","dia inteiro")
    parcial=dia.get("parcial",False)
    dia_label=dia_nome+" • "+dia_curto+(" • A PARTIR DAS %02dH"%dia["hora_inicio"] if parcial else "")
    pico=max(cs,key=lambda c:c["chuva_mm"])
    def beat(fala,foco,**d): return dict(tipo="frase",fala=fala,legenda=fala,dados=dict(foco=foco,dia=dia_label,fonte=dia["fonte"],periodo=periodo,**d))
    gancho=(f"{dia_nome} no Sul Fluminense! Maior volume previsto em {pico['nome']}, cerca de {words(pico['chuva_mm'])} milímetros." if pico["chuva_mm"]>=1 else f"Vai sair no {dia_nome.lower()}? Veja a previsão para o Sul Fluminense e Angra dos Reis.")
    if parcial: gancho=f"Para o restante deste sábado, a partir das {words(dia['hora_inicio'])} horas. "+gancho
    if pico["chuva_mm"]>=50: gancho+=" Evite áreas alagadas e acompanhe a Defesa Civil."
    beats=[beat(gancho,[pico["nome"]] if pico["chuva_mm"]>=1 else list(by))]
    for group in GROUPS:
        groupcs=[by[n] for n in group]
        lo=min(c["min"] for c in groupcs); hi=max(c["max"] for c in groupcs); mm=max(c["chuva_mm"] for c in groupcs)
        names=", ".join(group[:-1])+" e "+group[-1] if len(group)>1 else group[0]
        chuva=f" Até {words(mm)} milímetros de chuva." if mm>=1 else " Pouca ou nenhuma chuva prevista."
        beats.append(beat(f"{names}: de {words(lo)} a {words(hi)} graus."+chuva,group))
    fala="Agora, confira o domingo com a Bia." if personagem=="bira" else "Compartilhe com quem mora na região. Digite aqui o nome da sua cidade que eu te falo a previsão atualizada."
    beats.append(dict(tipo="cta",fala=fala,legenda=fala,dados=dict(chamada="DOMINGO COM BIA" if personagem=="bira" else "COMPARTILHE E COMENTE",sub="Previsão Sul Fluminense")))
    bloco={"date":dia["data"],"locations":[{"max_c":c["max"],"rain_mm":c["chuva_mm"]} for c in cs]}
    dest=Path(destino); dest.mkdir(parents=True,exist_ok=True)
    (dest/"LEGENDA.txt").write_text("\n".join(b["fala"] for b in beats)+"\nPeríodo: "+periodo+"\nFonte: "+dia["fonte"]+" | Mapas: IBGE\nPrevisão, não alerta oficial.")
    return {"forecast":{"today":bloco,"tomorrow":bloco}},cs,beats

def cena_mapa(p,cena,bat):
    from compor import _scene, paisagem
    polys=json.loads(Path(__file__).with_name("mapa_municipios.json").read_text())
    by={c["nome"]:c for c in p["cidades"]}
    pts=[xy for multi in polys.values() for poly in multi for ring in poly for xy in ring]
    xmin=min(x[0] for x in pts); xmax=max(x[0] for x in pts)
    ymin=min(x[1] for x in pts); ymax=max(x[1] for x in pts)
    scale=min(790/((xmax-xmin)*.922),355/(ymax-ymin))
    def xy(lo,la): return (450+(lo-(xmin+xmax)/2)*.922*scale,205- (la-(ymin+ymax)/2)*scale)
    def path(multi):
        out=[]
        for poly in multi:
            for ring in poly:
                out.append("M"+" L".join(f"{x:.1f},{y:.1f}" for x,y in (xy(*z[:2]) for z in ring))+"Z")
        return " ".join(out)
    def cor(mm): return "#445668" if mm<1 else "#69c5de" if mm<10 else "#268bc5" if mm<30 else "#6956d2" if mm<50 else "#dd6ab6"
    def e(t): return html.escape(str(t))
    blocks=[]
    for i in cena["batidas"]:
        d=bat[i]["dados"]; focus=set(d["foco"]); shapes=[]; dots=[]
        for n, multi in polys.items():
            c=by[n]; active=n in focus; x,y=xy(*COORD[n])
            shapes.append(f'<path d="{path(multi)}" fill="{cor(c["chuva_mm"])}" fill-opacity="{1 if active else .35}" stroke="{"#fff1a9" if active else "#688597"}" stroke-width="{3.5 if active else 1.2}" fill-rule="evenodd"/>')
            dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{5.5 if active else 2.5}" fill="{"#fff1a9" if active else "#8ca7b6"}"/>')
        if len(focus)>4: stats="Visão regional • previsão de chuva"
        else:
            stats="".join(f'<div style="display:flex;justify-content:space-between;gap:12px;font-size:29px;line-height:1.25"><span>{e(n)}</span><b style="color:#9de9ff">{by[n]["min"]}°/{by[n]["max"]}° · {by[n]["chuva_mm"]:g} mm</b></div>' for n in d["foco"])
        wet=any(by[n]["chuva_mm"]>=1 for n in focus)
        rain=''.join(f'<path d="M{(j*73)%900} {(j*43)%400} l-12 27" stroke="#a0d7ef" stroke-width="1.8" opacity=".20"/>' for j in range(45)) if wet else ""
        gust=max((by[n].get("rajada_kmh") or 0 for n in focus),default=0)
        wind=''.join(f'<path d="M{(j*111)%850} {(j*61)%360} q30 -8 55 0" fill="none" stroke="#dcecf6" opacity=".18" stroke-width="2"/>' for j in range(12)) if gust>=30 else ""
        blocks.append(f'''<div class="fr-texto" data-b="{i}" style="top:245px;left:50px;right:100px;height:635px;display:flex;flex-direction:column;align-items:stretch;justify-content:start;text-shadow:none;background:#0b1b2c;border:2px solid #304b60;border-radius:24px;padding:13px 18px;text-align:left;font-family:BarlowCB,sans-serif">
        <div style="font-size:34px;color:#fff1a9;text-align:center">{e(d["dia"].upper())} | SUL FLU</div>
        <svg viewBox="0 0 900 410" style="width:100%;height:390px;flex-shrink:0" xmlns="http://www.w3.org/2000/svg"><rect width="900" height="410" rx="18" fill="#132c40"/>{''.join(shapes)}{''.join(dots)}<g class="wm-rain">{rain}{wind}</g></svg>
        <div style="padding:0 8px">{stats}</div>
        <div style="font-size:19px;color:#a7bbc8;line-height:1.25;padding-top:5px">Chuva no período: cinza &lt; 1 · azul-claro 1–9 · azul 10–29 · roxo 30–49 · rosa ≥ 50 mm</div>
        <div style="font-size:19px;color:#b6c5d0">IBGE • {e(d["fonte"])} • efeitos ilustrativos, não radar</div></div>''')
    return _scene(cena,p,"#09192a",paisagem(p["ceu"],"f"+cena["id"],com_sol=False)+'<div class="qd-veu"></div>'+''.join(blocks))
