"""Mapa municipal offline, sincronizado à timeline do estúdio SulFlu."""
import html
import json
import math
import re
import unicodedata
from pathlib import Path

ASSETS = Path(__file__).parent / 'assets'


def normalizar(txt):
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFD', txt.lower()).encode('ascii', 'ignore').decode())


def momentos(p, cena, cidades):
    """Casa o nome inteiro: Barra Mansa não pode acender com Barra do Piraí."""
    indices = set(cena['batidas'])
    palavras = [w for w in p['palavras'] if w.get('b') in indices]
    saida = []
    for k, cidade in enumerate(cidades):
        nome = normalizar(cidade['nome'])
        for i, palavra in enumerate(palavras):
            trecho = ''
            for prox in palavras[i:i+6]:
                trecho += normalizar(prox['w'])
                if trecho == nome:
                    saida.append({'index': k, 'time': palavra['s']})
                    break
                if not nome.startswith(trecho):
                    break
            else:
                continue
            if trecho == nome:
                break
    return sorted(saida, key=lambda x: x['time'])


def metric(c, key, unit):
    v = c.get(key)
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        return '—'
    return f'{v:g}'.replace('.', ',') + unit


def comparacao(c):
    v=c.get('delta_max')
    if not isinstance(v,(int,float)) or isinstance(v,bool) or not math.isfinite(v):
        return 'COMPARAÇÃO INDISPONÍVEL'
    ref=html.escape(c.get('comparacao_referencia','hoje').upper())
    return format(v,'+g').replace('.',',') + '° VS. ' + ref

def chuva_label(c):
    if c.get('chuva_periodo'):
        return 'CHUVA: ' + html.escape(c['chuva_periodo'])
    return 'CHUVA NO DIA: ' + metric(c,'chuva_mm',' mm')

def nota_comparacao(cidades):
    ref=cidades[0].get('comparacao_referencia','hoje')
    return 'Máxima de hoje vs. ontem' if ref=='ontem' else 'Máxima de amanhã vs. hoje'


def cena_mapa(p, cena, bat):
    cidades = bat[cena['batidas'][0]]['dados']['cidades']
    geo = json.loads((ASSETS / 'municipios.json').read_text())
    por_nome = {f['properties']['name']: f for f in geo['features']}
    if any(c['nome'] not in por_nome for c in cidades):
        raise ValueError('Município do boletim ausente da malha do mapa')
    fim = min([c['ini'] for c in p['cenas'] if c['ini'] > cena['ini']] or [p['dur']])
    dados = {'geo': geo, 'cities': cidades, 'moments': momentos(p, cena, cidades), 'start': cena['ini'], 'end': fim}
    data = p.get('data_previsao', p['data'])
    data = '/'.join(reversed(data.split('-')))
    rows = ''.join(f'''<div class="sf-row" id="{cena['id']}-row-{i}" data-qa-bounds="true">
      <div class="sf-city"><b>{i+1:02}</b> {html.escape(c['nome'])}</div>
      <div class="sf-temp"><span>{metric(c,'min','°')}</span> / {metric(c,'max','°')}</div>
      <div class="sf-delta">MÁXIMA: {comparacao(c)}</div>
      <div class="sf-rain">{chuva_label(c)}</div>
      </div>''' for i,c in enumerate(cidades))
    return f'''<section id="{cena['id']}" class="scene clip" data-start="{cena['ini']}" data-duration="{p['dur']-cena['ini']}" data-track-index="1" style="background:#0b2131">
      <div class="sf-heading">SUL FLUMINENSE <span>NO MAPA</span></div>
      <div class="sf-date">PREVISÃO PARA {html.escape(data)} • MÍN / MÁX</div>
      <div class="sf-map" id="{cena['id']}-map"></div><div class="sf-list">{rows}</div>
      <div class="sf-note">{nota_comparacao(cidades)} • horários de Brasília</div>
      <script type="application/json" class="sf-data">{json.dumps(dados,ensure_ascii=False).replace('</','<\\/')}</script>
      </section>'''


CSS = '''
.sf-heading{position:absolute;top:247px;left:56px;font-size:48px;font-weight:800;letter-spacing:-1px}.sf-heading span{color:#72dfc9}
.sf-date{position:absolute;top:316px;left:58px;font-size:24px;color:#bed1dc}
.sf-map{position:absolute;left:42px;top:407px;width:500px;height:500px}
.sf-list{position:absolute;left:574px;top:374px;width:456px}
.sf-row{height:112px;border-bottom:1px solid #355266;padding:8px 12px;border-radius:8px}
.sf-city{font-size:25px;line-height:30px;font-weight:700;white-space:nowrap}.sf-city b{font-size:22px;color:#72dfc9}
.sf-temp{font-size:30px;font-weight:800;line-height:32px}.sf-temp span{color:#9ab9cd}
.sf-delta{font-size:18px;line-height:24px;color:#ffd284}.sf-rain{font-size:16px;line-height:23px;color:#bdcfd8}.sf-rain b{color:#ffd284}
.sf-note{position:absolute;top:960px;left:52px;font-size:21px;color:#bdd1dc}
'''

JS = '''
document.querySelectorAll('.sf-data').forEach(function(el){
 var data=JSON.parse(el.textContent),scene=el.closest('.scene'),id=scene.id;
 var selected=data.cities.map(function(c){return c.nome;});
 var features=data.geo.features.filter(function(f){return f.properties.name!=='Angra dos Reis'||selected.includes('Angra dos Reis');});
 var points=[];features.forEach(function(f){var ps=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;ps.forEach(function(p){p.forEach(function(r){points.push.apply(points,r);});});});
 var xs=points.map(function(p){return p[0];}),ys=points.map(function(p){return p[1];});
 var x0=Math.min.apply(null,xs),x1=Math.max.apply(null,xs),y0=Math.min.apply(null,ys),y1=Math.max.apply(null,ys);
 var scale=Math.min(440/((x1-x0)*.925),440/(y1-y0));
 function xy(p){return [250+(p[0]-(x0+x1)/2)*.925*scale,250-(p[1]-(y0+y1)/2)*scale];}
 var draw=SVG().addTo('#'+id+'-map').size(500,500),paths={};
 features.forEach(function(f){var polys=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;
 var d=polys.map(function(poly){return poly.map(function(ring){return 'M'+ring.map(function(p){return xy(p).join(',');}).join(' L')+'Z';}).join(' ');}).join(' ');
 paths[f.properties.name]=draw.path(d).fill(selected.includes(f.properties.name)?'#315d6e':'#182f40').stroke({color:'#7396a5',width:1.4,linejoin:'round'}).node;
 });
 var seats={'Volta Redonda':[-44.1041,-22.5231],'Quatis':[-44.2578,-22.4064],'Barra Mansa':[-44.1712,-22.5441],'Pinheiral':[-44.0022,-22.5136],'Resende':[-44.4468,-22.4686],'Piraí':[-43.8981,-22.6289],'Porto Real':[-44.2947,-22.4189],'Rio Claro':[-44.1400,-22.7203],'Barra do Piraí':[-43.8256,-22.4711],'Itatiaia':[-44.5636,-22.4906],'Valença':[-43.7003,-22.2456],'Angra dos Reis':[-44.3181,-23.0067]};
 var positions=[];
 data.cities.forEach(function(c,k){var actual=xy(seats[c.nome]),pos=actual.slice();
 for(var attempt=0;attempt<30&&positions.some(function(p){return Math.hypot(p[0]-pos[0],p[1]-pos[1])<34;});attempt++){pos[0]=actual[0]+Math.cos(attempt*2.4)*(25+attempt*3);pos[1]=actual[1]+Math.sin(attempt*2.4)*(25+attempt*3);}
 positions.push(pos);draw.line(actual[0],actual[1],pos[0],pos[1]).stroke({color:'#d3eee7',width:1.5});
 draw.circle(30).center(pos[0],pos[1]).fill('#102a3c').stroke({color:'#7de4cd',width:2});draw.text(String(k+1)).font({family:'Poppins',size:19,weight:700}).fill('#ffffff').center(pos[0],pos[1]);
 });
 tl.to('#ap-bracoD',{rotation:0,svgOrigin:'353 428',duration:.6,ease:'sine.inOut'},data.end-.6);
 tl.to('.pupila',{x:0,y:0,duration:.5},data.end-.5);
 tl.fromTo('#'+id+'-map',{opacity:0,y:15},{opacity:1,y:0,duration:.4},data.start+.1);
 tl.fromTo('#'+id+' .sf-row',{opacity:0,x:20},{opacity:1,x:0,duration:.3,stagger:.06},data.start+.1);
 data.moments.forEach(function(m,j){var city=data.cities[m.index],path=paths[city.nome],row=document.getElementById(id+'-row-'+m.index);
 var end=j+1<data.moments.length?data.moments[j+1].time:data.end;
 var target=xy(seats[city.nome]);
 var angle=Math.atan2(407+target[1]-1438,42+target[0]-343)*180/Math.PI-Math.atan2(136.5,64.5)*180/Math.PI;
 tl.to('#ap-bracoD',{rotation:Math.max(-3,Math.min(3,(target[0]-250)/60)),svgOrigin:'353 428',duration:.55,ease:'sine.inOut'},m.time);
 tl.to('#ap-dedo',{rotation:Math.atan2(407+target[1]-1280,42+target[0]-470)*180/Math.PI+90,svgOrigin:'480 270',duration:.55,ease:'sine.inOut'},m.time);
 tl.to('.pupila',{x:(target[0]-250)/65,y:-5,duration:.5,ease:'sine.inOut'},m.time);
 tl.set(path,{fill:'#70dfc8'},m.time);tl.set(row,{backgroundColor:'#254d59'},m.time);
 tl.set(path,{fill:'#315d6e'},end);tl.set(row,{backgroundColor:'transparent'},end);
 });
});
'''


def instalar(namespace):
    original = namespace['compor']
    namespace['FAB']['quadro'] = cena_mapa
    def compor(p):
        page = original(p)
        page = page.replace('</style>', CSS + '\n</style>', 1)
        page = page.replace('<script src="assets/vendor/gsap.min.js"></script>', '<script src="assets/vendor/gsap.min.js"></script><script src="assets/svg.min.js"></script>', 1)
        marker = 'window.__timelines["main"] = tl;'
        if page.count(marker) != 1:
            raise ValueError('Timeline do motor mudou; revisar integração do mapa')
        return page.replace(marker, JS + '\n' + marker, 1)
    namespace['compor'] = compor
