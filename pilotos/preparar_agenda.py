"""Adapta somente a cópia local do motor oficial para o piloto SulFlu."""
import base64, html, io, json, sys
from pathlib import Path
import requests, yaml
from PIL import Image, ImageOps
motor=Path(sys.argv[1]).resolve()
spec=Path(sys.argv[2]).resolve()
r=yaml.safe_load(spec.read_text(encoding="utf-8"))
events=[x for x in r["falas"] if x["cena"]=="cartaz"]
cfg=motor/"config/estado.yaml"
c=yaml.safe_load(cfg.read_text(encoding="utf-8"))
c.update(nome="Sul Fluminense",curto="Sul Fluminense",marca="PREVISÃO SUL FLUMINENSE",marca_falada="Previsão Sul Fluminense",handle="previsaosulflu",repo="pabloramoa-dev/previsao-sul-fluminense",slogan="O tempo do Sul Fluminense.",recorte={"lat_min":-23.5,"lat_max":-22.0,"lon_min":-45.0,"lon_max":-43.4})
c["apresentadores"]={"bira":{"cargo":"AGENDA DO SUL FLUMINENSE"},"bia":{"cargo":"AGENDA DO SUL FLUMINENSE"}}
cfg.write_text(yaml.safe_dump(c,allow_unicode=True,sort_keys=False),encoding="utf-8")
s=requests.Session()
s.headers["User-Agent"]="PrevisaoSulFlu/1.0 (piloto editorial)"
def photo(url):
    if not url: return ""
    try:
        resp=s.get(url,timeout=18)
        resp.raise_for_status()
        if len(resp.content)>15000000: raise ValueError("imagem muito grande")
        im=ImageOps.exif_transpose(Image.open(io.BytesIO(resp.content))).convert("RGB")
        im.thumbnail((900,450))
        b=io.BytesIO(); im.save(b,format="JPEG",quality=82)
        return "data:image/jpeg;base64,"+base64.b64encode(b.getvalue()).decode()
    except Exception as e:
        print("Foto indisponível:",url,str(e)); return ""
# Geographic projection, optional official state mesh. Never substitute unrelated photos.
xmin,xmax,ymin,ymax=-44.9,-43.9,-23.35,-22.25
def xy(lon,lat):
    return ((lon-xmin)/(xmax-xmin)*320,(ymax-lat)/(ymax-ymin)*190)
paths=[]
try:
    res=s.get("https://servicodados.ibge.gov.br/api/v3/malhas/estados/33?formato=application/vnd.geo+json&qualidade=minima",timeout=20)
    res.raise_for_status()
    for f in res.json()["features"]:
        g=f["geometry"]
        polygons=g["coordinates"] if g["type"]=="MultiPolygon" else [g["coordinates"]]
        for poly in polygons:
            for ring in poly:
                pts=[xy(p[0],p[1]) for p in ring]
                paths.append("M"+" L".join(f"{x:.1f},{y:.1f}" for x,y in pts)+" Z")
except Exception as e:
    print("Malha oficial indisponível; manter apenas pontos geográficos:",str(e))
def mapa(current):
    outline="".join('<path d="'+p+'" fill="#d8eadf" stroke="#759d88" stroke-width="1"/>' for p in paths)
    dots=[]
    for e in events:
        x,y=xy(float(e["lon"]),float(e["lat"]))
        if e is current: continue
        dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="#507b91"/>')
    x,y=xy(float(current["lon"]),float(current["lat"]))
    dots.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="#de463a" stroke="white" stroke-width="3"/>')
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 190" width="100%" height="100%" style="display:block;background:#e8f4fa;border-radius:12px;overflow:hidden">'+outline+"".join(dots)+'</svg>'
media={}
for e in events:
    url=photo(e.get("foto",""))
    img=('<img src="'+url+'" style="width:100%;height:160px;object-fit:contain;background:#142d40;border-radius:10px"/>') if url else ""
    photo_box='<div style="flex:1;min-width:0">'+img+'<div style="font-size:19px;color:#24465b;text-align:center">Foto: Prefeitura</div></div>' if img else ""
    map_box='<div style="width:'+("290px" if img else "100%")+';height:180px;flex-shrink:0">'+mapa(e)+'</div>'
    media[e["rotulo"]]='<div style="display:flex;gap:16px;align-items:center;margin-top:10px;height:188px;overflow:hidden">'+photo_box+map_box+'</div>'
p=motor/"hyperframes/comunicado_dupla.py"
source=p.read_text(encoding="utf-8")
anchor="  {linhas}\n </div>"
assert source.count(anchor)==1,"Estrutura oficial do cartaz mudou"
source=source.replace(anchor,"  {linhas}\n  {midia_agenda(d)}\n </div>",1)
marker="def cena_cartaz(p, cena, bat):"
assert source.count(marker)==1
source=source.replace(marker,"MIDIA_AGENDA = "+repr(media)+"\n\ndef midia_agenda(d):\n    return MIDIA_AGENDA.get(d.get('rotulo'), '')\n\n"+marker,1)
p.write_text(source,encoding="utf-8")
print("Motor oficial adaptado apenas nesta execução; fotos recuperadas:",sum("data:image" in v for v in media.values()),"/",len(events))
