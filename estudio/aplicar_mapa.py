"""Instala a camada visual no checkout isolado do motor, sem editar o RJ."""
from pathlib import Path
import shutil
import sys

source = Path(__file__).resolve().parent
motor = Path(sys.argv[1]).resolve()
target = motor / 'hyperframes'
shutil.copy2(source / 'mapa_visual.py', target / 'mapa_visual.py')
for name in ('municipios.json', 'svg.min.js', 'SVGJS_LICENSE.txt'):
    shutil.copy2(source / 'assets' / name, target / 'assets' / name)
p = target / 'compor.py'
s = p.read_text()
s = s.replace('if (c.tipo === "quadro") {{', 'if (c.tipo === "quadro" && !q(id, ".sf-data")) {{')
hook = '\nfrom mapa_visual import instalar as _instalar_mapa_sulflu\n_instalar_mapa_sulflu(globals())\n'
if hook not in s:
    p.write_text(s + hook)
print('Mapa SulFlu instalado: contornos locais e timeline determinística')
