# Mapa do Sul Fluminense

`municipios.json`: subconjunto de 12 municípios da malha RJ disponível em
https://github.com/tbrugz/geodata-br/blob/master/geojson/geojs-33-mun.json
obtido em 09/12/2026. Uso exclusivamente ilustrativo dos contornos municipais.
Os pontos numerados usam coordenadas das sedes, com deslocamento de rótulos
e linhas de ligação quando próximos. Não representa radar nem distribuição
espacial da chuva dentro de um município.

`svg.min.js`: SVG.js 3.2.8, licença MIT em `SVGJS_LICENSE.txt`.
Todos os recursos são locais; não há CDN nem API adicional durante o render.

O workflow instala `mapa_visual.py` no checkout isolado do motor RJ e substitui
somente a cena do quadro regional. A voz, os horários, o CTA e a publicação
continuam nos caminhos existentes. As cores destacam a cidade narrada, não
nível de risco. A sincronização usa os tempos de palavras estimados pelo motor,
não alinhamento fonético. Ausência de valor é exibida como travessão.

Validação: `python -m unittest discover -s estudio -p test_mapa_visual.py`.
Reversão: remover a chamada a `estudio/aplicar_mapa.py` do workflow.
