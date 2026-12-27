"""Instala no checkout isolado do motor a abertura do Reel das 18h com o aviso do INMET."""
from pathlib import Path
import shutil
import sys

RAIZ = Path(__file__).resolve().parents[1]
MODULOS = ("alerta_completo.py", "alerta_amanha.py", "politica_alertas.py", "padrao_alertas.py")


def trocar(texto, antigo, novo):
    if novo in texto:
        return texto
    if texto.count(antigo) != 1:
        raise RuntimeError("Motor mudou; revisar integração: " + antigo[:70])
    return texto.replace(antigo, novo, 1)


def instalar(motor):
    # Copiados para o motor: pôr a raiz do canal no PYTHONPATH esconderia o pacote src do motor.
    destino = Path(motor) / "hyperframes"
    (destino / "config").mkdir(exist_ok=True)
    for nome in MODULOS:
        shutil.copy2(RAIZ / nome, destino / nome)
    shutil.copy2(RAIZ / "config/cidades_principais.json", destino / "config/cidades_principais.json")
    p = destino / "compor.py"
    trecho = 'def cena_alerta(p, cena, bat):\n    b = bat[cena["batidas"][0]]\n    d = b["dados"]\n'
    # Mesmo painel do plantão de alertas deste canal (padrao_alertas.py).
    s = trocar(p.read_text(encoding="utf-8"), trecho, trecho + '''    if d.get("fonte_painel"):
        from padrao_alertas import painel_html, icone_inundacao, icone_tempo, tema_visual
        tema = d.get("tema") or tema_visual(b)
        ico = icone_inundacao() if tema == "inundacao" else icone_tempo(tema, 92) if tema != "tempo" else ""
        return _scene(cena, p, RED, painel_html(d, ico))
''')
    p.write_text(s, encoding="utf-8")
    p = Path(motor) / "hyperframes/gerar_hf.py"
    narra = "    segs = narrar(batidas, personagem, work)\n"
    s = trocar(p.read_text(encoding="utf-8"), narra, narra + '''    if (batidas[0].get("dados") or {}).get("estado_aviso") == "AMANHÃ":   # vai também para o Story: até 60 s
        from alerta_completo import caber_no_story
        for _ in range(3):              # corta, narra e mede de novo
            batidas, _mudou = caber_no_story(batidas, [s["fim"] - s["ini"] for s in segs])
            if not _mudou:
                break
            print(f"[alerta_amanha] roteiro ajustado para o Story: {len(batidas)} batidas")
            segs = narrar(batidas, personagem, work)
''')
    p.write_text(s, encoding="utf-8")


if __name__ == "__main__":
    instalar(sys.argv[1])
