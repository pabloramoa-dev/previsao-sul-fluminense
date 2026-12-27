"""Atualiza somente o rig do apresentador no motor fixado do SulFlu.

Executar depois dos patches regionais. Mantém identidade, quadros e roteiro.
Falha se o motor não tiver os pontos de integração esperados.
"""
from pathlib import Path
import re
import shutil
import sys

POSES = '# Coordenadas no SVG: cotovelo, mão e ponta do indicador. O ombro (353,428)\n# é fixo. A interpolação sem overshoot mantém o braço do lado direito, fora\n# da cabeça e do pescoço. A pose neutra tem o antebraço para baixo.\nBRACO_D_POSES = {\n    "repouso": (381, 484, 399, 546, 399, 546),\n    "alto": (411, 474, 453, 414, 484, 382),\n    "medio": (414, 475, 470, 434, 510, 415),\n    "baixo": (414, 482, 478, 457, 516, 463),\n}\n\n\n'

SVG = '    # Cotovelo articulado e indicador: nunca girar o grupo inteiro.\n    ex, ey, hx, hy, fx, fy = BRACO_D_POSES["repouso"]\n    caminho = f"M353 428 L{ex} {ey} L{hx} {hy}"\n    dedo = f"M{hx} {hy} L{fx} {fy}"\n    braco[\'D\'] = (f\'<g id="ap-bracoD"><path class="ap-segmentoD" d="{caminho}" fill="none" \'\n                  f\'stroke="{INK}" stroke-width="44" stroke-linecap="round" stroke-linejoin="round"/>\'\n                  f\'<path class="ap-segmentoD" d="{caminho}" fill="none" stroke="{camisa}" \'\n                  f\'stroke-width="30" stroke-linecap="round" stroke-linejoin="round"/>\'\n                  f\'<g id="ap-dedo" opacity="0"><path class="ap-indicadorD" d="{dedo}" stroke="{INK}" stroke-width="22" stroke-linecap="round"/>\'\n                  f\'<path class="ap-indicadorD" d="{dedo}" stroke="{pele}" stroke-width="13" stroke-linecap="round"/></g>\'\n                  f\'<circle id="ap-maoD" cx="{hx}" cy="{hy}" r="24" fill="{pele}" stroke="{INK}" stroke-width="7"/></g>\')\n'

JS = '  // Cada pose usa os mesmos pontos SVG; o GSAP interpola somente coordenadas.\n  // Easing monotônico evita que mão e cotovelo ultrapassem a zona segura.\n  function posarBracoD(nome, t, duracao) {{\n    var p = D.bracoD[nome];\n    var caminho = "M353 428 L" + p[0] + " " + p[1] + " L" + p[2] + " " + p[3];\n    var dedo = "M" + p[2] + " " + p[3] + " L" + p[4] + " " + p[5];\n    tl.to(".ap-segmentoD", {{attr:{{d:caminho}}, duration:duracao, ease:"sine.inOut"}}, t);\n    tl.to("#ap-maoD", {{attr:{{cx:p[2],cy:p[3]}}, duration:duracao, ease:"sine.inOut"}}, t);\n    tl.to(".ap-indicadorD", {{attr:{{d:dedo}}, duration:duracao, ease:"sine.inOut"}}, t);\n    tl.to("#ap-dedo", {{opacity:nome === "repouso" ? 0 : 1, duration:duracao, ease:"sine.inOut"}}, t);\n  }}\n'

DADO = '    if (dado) {{\n      // braço direito: aponta sem rodar através do pescoço; repouso antes da próxima cena.\n      var janelaD = c.fim - c.ini;\n      if (janelaD >= 0.7) {{\n        posarBracoD("alto", c.ini + 0.1, 0.3);\n        posarBracoD("repouso", c.fim - 0.3, 0.3);\n      }}\n    }}\n'

ANGULO = '      var angulo = Math.max(0, Math.min(16, Math.abs(graus[d.gesto] || 0) * (Number(d.energia) || 0)));'

WRAPPER = '# ---------------------------------------------- proteção anatômica (rede) ---\n# Padrão da rede (17/12/2026): todo HTML sai com o rig_anatomico.js logo\n# depois do GSAP — limites de ombro/dedo e anticolisão com cabeça, pescoço e\n# tronco em todos os quadros. Ver hyperframes/rig_anatomico.py.\nimport sys as _sys  # noqa: E402\nfrom pathlib import Path as _Path  # noqa: E402\nif str(_Path(__file__).resolve().parent) not in _sys.path:\n    _sys.path.insert(0, str(_Path(__file__).resolve().parent))\nimport rig_anatomico as _rig_anatomico  # noqa: E402\n\n_compor_sem_protecao = compor\n\n\ndef compor(p):  # noqa: F811\n    return _rig_anatomico.injetar(_compor_sem_protecao(p))\n'


def corrigir(s):
    if 'BRACO_D_POSES = ' in s:
        return s
    marker = 'def apresentador_svg('
    assert s.count(marker) == 1, 'apresentador não encontrado'
    s = s.replace(marker, POSES + marker, 1)
    a = s.index('    braco = {}')
    b = s.index('    ombro_d =', a)
    base = s[a:b]
    # Mantém o braço esquerdo e substitui qualquer desenho antigo do direito.
    pos = base.find("    braco['D'] =")
    if pos >= 0:
        base = base[:pos]
    s = s[:a] + base + SVG + s[b:]
    marker = '        "direcao": p.get("direcao", []),'
    assert s.count(marker) == 1
    s = s.replace(marker, marker + '\n        "bracoD": BRACO_D_POSES,')
    marker = '  var ombroE = svg.getAttribute("data-ombro-e");\n'
    assert s.count(marker) == 1
    s = s.replace(marker, marker + JS)
    s = re.sub(r'      var angulo = [^\n]+;', lambda m: ANGULO, s)
    a = s.index('    if (dado) {{')
    b = s.index('\n    }}', a) + len('\n    }}\n')
    s = s[:a] + DADO + s[b:]
    # Quadros antigos usam rotações do ombro/dedo para apontar cada linha.
    s = re.sub(r'          var rot = [^\n]+;\n          tl.to\("#ap-bracoD"[^\n]+\n          tl.to\("#ap-dedo"[^\n]+\n',
        '          var pose = a.y < 620 ? "alto" : (a.y > 800 ? "baixo" : "medio");\n'
        '          if (a.t + 0.4 <= c.fim - 0.4) posarBracoD(pose, a.t, 0.4);\n', s)
    s = re.sub(r'        var volta = [^\n]+;\n        tl.to\("#ap-bracoD"[^\n]+\n        tl.to\("#ap-dedo"[^\n]+\n',
        '        var volta = Math.max(c.ini, c.fim - 0.4);\n'
        '        posarBracoD("repouso", volta, Math.min(0.4, c.fim - volta));\n', s)
    assert not re.search(r'tl\.(to|fromTo)\("#ap-(bracoD|dedo)"[^\n]*rotation', s), 'rotação antiga restante'
    if '_rig_anatomico.injetar' not in s:
        s += '\n\n' + WRAPPER
    compile(s, 'compor.py', 'exec')
    return s


def instalar(motor):
    motor = Path(motor)
    p = motor / 'hyperframes/compor.py'
    p.write_text(corrigir(p.read_text(encoding='utf-8')), encoding='utf-8')
    raiz = Path(__file__).resolve().parents[1]
    (motor / 'video').mkdir(exist_ok=True)
    shutil.copy2(raiz / 'video/validate-anatomy.mjs', motor / 'video/validate-anatomy.mjs')
    gerador = motor / 'hyperframes/gerar_hf.py'
    codigo = gerador.read_text(encoding='utf-8')
    linha = "    run(['node', RAIZ/'video/validate-production-layout.mjs', AQUI], env=env, cwd=AQUI)"
    if 'validate-anatomy.mjs' not in codigo:
        assert codigo.count(linha) == 1, 'ponto de validação não encontrado'
        codigo = codigo.replace(linha, linha + "\n    run(['node', RAIZ/'video/validate-anatomy.mjs', AQUI, '--estrito'], env=env, cwd=AQUI)")
    gerador.write_text(codigo, encoding='utf-8')
    for nome in ('rig_anatomico.py', 'rig_anatomico.js'):
        shutil.copy2(raiz / 'hyperframes' / nome, motor / 'hyperframes' / nome)

if __name__ == '__main__':
    instalar(sys.argv[1])
