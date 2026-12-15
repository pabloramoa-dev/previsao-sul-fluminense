"""Piloto institucional isolado: motor atual Bira/SulFlu, sem previsão datada."""
import datetime as dt
import html
import json
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "motor" / "hyperframes"))
sys.path.insert(0, str(root / "motor"))
import gerar_hf as hf
import regional
import compor as c
import mapa_visual

out = root / "saida" / "REEL.mp4"
out.parent.mkdir(parents=True, exist_ok=True)
names = ["Volta Redonda", "Barra Mansa", "Resende", "Angra dos Reis", "Valença"]
cities = [{"nome": n, "cond": "sol"} for n in names]
def beat(kind, text, **data):
    return {"tipo": kind, "fala": text, "legenda": text, "dados": data}
beats = [
    beat("frase", "Escreva aqui embaixo o nome da sua cidade, que eu te falo a previsão atualizada!"),
    beat("resumo", "Aqui você acompanha o tempo em Volta Redonda, Barra Mansa, Resende, Angra dos Reis, Valença e toda a região.", cidades=cities, titulo="SUL FLUMINENSE"),
    beat("frase", "Temos previsões atualizadas todos os dias, mapas meteorológicos e alertas da Defesa Civil."),
    beat("frase", "É só comentar o nome da sua cidade. Experimente agora!"),
    beat("cta", "Siga agora o Previsão Sul Fluminense e não deixe o tempo pegar você de surpresa!", chamada="SIGA A PREVISÃO", sub="Comente sua cidade"),
]
def preparar(*args):
    block = {"date": dt.date.today().isoformat(), "locations": []}
    return {"forecast": {"today": block, "tomorrow": block}}, cities, beats
regional.preparar_boletim = preparar

original_map = c.FAB["quadro"]
def map_promo(p, scene, bat):
    page = original_map(p, scene, bat)
    page = re.sub(r'<div class="sf-date">.*?</div>', '<div class="sf-date">PREVISÕES REGIONALIZADAS TODOS OS DIAS</div>', page)
    page = re.sub(r'<div class="sf-(?:temp|delta|rain)">.*?</div>', '', page, flags=re.S)
    page = re.sub(r'<div class="sf-note">.*?</div>', '<div class="sf-note">Comente o nome da sua cidade</div>', page)
    return page
c.FAB["quadro"] = map_promo
orig_frase = c.FAB["frase"]
def frase(p, scene, bat):
    page = orig_frase(p, scene, bat)
    if 3 in scene["batidas"]:
        page = page.replace(html.escape(beats[3]["legenda"].upper()), "EXEMPLO DE COMENTÁRIO: BARRA MANSA")
    return page
c.FAB["frase"] = frase
c.ticker = lambda p: '<div class="tk-faixa"><div class="tk-rot">SUL FLU</div><div class="tk-janela"><div id="tk-trilho">COMENTE SUA CIDADE &#9679; SIGA @PREVISAOSULFLU &#9679; PREVISÃO ATUALIZADA TODOS OS DIAS &#9679; COMENTE SUA CIDADE &#9679; SIGA @PREVISAOSULFLU</div></div></div>'
orig = c.compor
def compose(p):
    page = orig(p)
    page = re.sub(r'(<div class="hud-nome">).*?(</div>)', r'\g<1>PREVISÃO SUL FLU\g<2>', page)
    page = re.sub(r'(<div class="hud-rel">).*?(</div>)', r'\g<1>DIÁRIO\g<2>', page)
    return page.replace("Previsão RJ — HyperFrames", "Previsão Sul Fluminense — HyperFrames")
c.compor = compose
pkg, bat, segs, work = hf.preparar("bira", out)
hf.renderizar(out, pkg)
hf.entregar("bira", out, pkg, bat, segs, work)
(out.parent / "LEGENDA.txt").write_text("Previsão do tempo no Sul Fluminense, com informações regionalizadas e alertas da Defesa Civil. Comente o nome da sua cidade para receber a previsão atualizada. Siga @previsaosulflu para acompanhar o tempo diariamente.\n", encoding="utf-8")
