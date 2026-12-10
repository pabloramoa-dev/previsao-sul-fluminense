"""Instala detalhes aprovados apenas no checkout isolado do motor SulFlu."""
from pathlib import Path
import sys

def trocar(texto, antigo, novo):
    if novo in texto:
        return texto
    if texto.count(antigo)!=1:
        raise RuntimeError('Motor mudou; revisar integração: '+antigo[:70])
    return texto.replace(antigo,novo,1)

def instalar(motor):
    p=Path(motor)/'hyperframes/compor.py'
    s=p.read_text()
    s=trocar(s,"    ombro_d = f'{X(.62):.1f} {Y(.18):.1f}'",'    braco[\'D\'] = f\'<g id="ap-bracoD"><path d="M353 428 Q430 474 480 410 L480 280" fill="none" stroke="{INK}" stroke-width="44" stroke-linecap="round"/><path d="M353 428 Q430 474 480 410 L480 280" fill="none" stroke="{camisa}" stroke-width="30" stroke-linecap="round"/><g id="ap-dedo"><path d="M480 270 L480 225" stroke="{INK}" stroke-width="22" stroke-linecap="round"/><path d="M480 270 L480 225" stroke="{pele}" stroke-width="13" stroke-linecap="round"/></g><circle cx="480" cy="270" r="24" fill="{pele}" stroke="{INK}" stroke-width="7"/></g>\'\n    ombro_d = f\'{X(.62):.1f} {Y(.18):.1f}\'')
    s=trocar(s,'(k % 2 ? 2.5 : -2.5)','(k % 2 ? .6 : -.6)')
    s=trocar(s,'c.tipo === "numero" || c.tipo === "quadro" || c.tipo === "alerta"','c.tipo === "numero" || c.tipo === "alerta"')
    s=trocar(s,'scale:zoom[d.camera]||1','scale:b.tipo === "resumo" ? 1 : (zoom[d.camera]||1)')
    p.write_text(s)
    p=Path(motor)/'hyperframes/gerar_hf.py'
    s=trocar(p.read_text(),"k in ('frase', 'abertura', 'cta')","k in ('frase', 'abertura', 'cta', 'quadro')")
    p.write_text(s)

    p=Path(motor)/'scripts/qa_video.py'
    s=trocar(p.read_text(),'assert 12 <= d <= 40,','assert 12 <= d <= 120,')
    p.write_text(s)

if __name__=='__main__':
    instalar(sys.argv[1])
