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

def _tempo_de(p, batida, palavra):
    """Instante em que a palavra é dita na batida; None se não for dita."""
    alvo = normalizar(palavra)
    return next((w['s'] for w in p.get('palavras') or [] if w.get('b') == batida and normalizar(w['w']) == alvo), None)


def tela_numero(p, i, batida, d, sai, primeira):
    """Lugar, número grande e selos que entram quando a palavra é dita."""
    ini, fim = batida['ini'], batida['fim']
    selos = ''
    for k, selo in enumerate(d['selos']):
        t = _tempo_de(p, i, selo['palavra'])
        t = ini + (fim - ini) * (k + 1) / (len(d['selos']) + 1) if t is None else t
        selos += f'<div class="sf-selo" data-t="{round(t, 3)}" data-qa-bounds="true">{html.escape(selo["texto"].upper())}</div>'
    bairro = f'<div class="sf-ab-bairro">BAIRRO: {html.escape(d["bairro"].upper())}</div>' if d.get('bairro') else ''
    tam = min(118, int(1900 / max(1, len(d['cidade']))))
    num = min(330, int(1250 / max(1, len(d["numero"]))))
    return f"""<div class="sf-ab{' sf-ab-alerta' if d.get('alerta') else ''}" data-ini="{ini}" data-sai="{sai}"{' data-primeira="1"' if primeira else ''}>
      <div class="sf-ab-tag">{html.escape(d['tag'].upper())}</div>
      <div class="sf-ab-cidade" style="font-size:{tam}px" data-qa-bounds="true">{html.escape(d['cidade'].upper())}</div>
      <div class="sf-ab-linha"><div class="sf-ab-num" style="font-size:{num}px">{html.escape(d['numero'])}</div>
      <div><div class="sf-ab-rot">{html.escape(d['rotulo'].upper())}</div>{bairro}</div></div>
      <div class="sf-selos">{selos}</div></div>"""


def cena_com_numero(p, cena, bat, original):
    """Abertura e maior chuva: número grande no lugar da frase que a legenda já mostra.

    Na primeira cena tudo nasce visível: o primeiro quadro também é a vitrine do Reel."""
    pagina = original(p, cena, bat)
    for k, i in enumerate(cena['batidas']):
        d = (bat[i].get('dados') or {}).get('tela')
        if not d:
            continue
        sai = bat[cena['batidas'][k + 1]]['ini'] if k + 1 < len(cena['batidas']) else ''
        tela = tela_numero(p, i, bat[i], d, sai, k == 0 and p['cenas'][0] is cena)
        pagina = pagina.replace(f'class="fr-texto" data-b="{i}" style="', f'class="fr-texto" data-b="{i}" style="display:none;', 1)
        corte = pagina.rindex('</div>')
        pagina = pagina[:corte] + tela + pagina[corte:]
    return pagina


def resumo_linha(c):
    """Segunda linha da cidade: hora da chuva e diferença da máxima, sem inventar dado."""
    chuva = chuva_label(c).replace('SEM CHUVA SIGNIFICATIVA', 'SEM')
    if len((c.get('chuva_periodo') or '').split(' / ')) == 4:
        chuva = 'CHUVA: O DIA TODO'
    v = c.get('delta_max')
    if not isinstance(v, (int, float)) or isinstance(v, bool) or not math.isfinite(v):
        return chuva
    return f'{chuva} <i>{comparacao(c)}</i>'


def inteiro(c, key):
    """Mesmo arredondamento da fala: a tela mostra o número que se ouve."""
    v = c.get(key)
    return metric({key: round(v)} if metric(c, key, '') != '—' else {}, key, '°')


def cena_mapa(p, cena, bat):
    cidades = bat[cena['batidas'][0]]['dados']['cidades']
    geo = json.loads((ASSETS / 'municipios.json').read_text())
    por_nome = {f['properties']['name']: f for f in geo['features']}
    if any(c['nome'] not in por_nome for c in cidades):
        raise ValueError('Município do boletim ausente da malha do mapa')
    fim = min([c['ini'] for c in p['cenas'] if c['ini'] > cena['ini']] or [p['dur']])
    falas = momentos(p, cena, cidades)
    dados = {'geo': geo, 'cities': cidades, 'moments': falas, 'start': cena['ini'], 'end': fim}
    data = p.get('data_previsao', p['data'])
    data = '/'.join(reversed(data.split('-')))
    # Números da cidade entram com a fala; cidade não casada já nasce completa.
    ditas = {m['index'] for m in falas}
    rows = ''.join(f"""<div class="sf-row" id="{cena['id']}-row-{i}" data-qa-bounds="true"{' data-espera="1"' if i in ditas else ''}>
      <b class="sf-n">{i+1}</b>
      <div class="sf-info"><div class="sf-city">{html.escape(c['nome'].upper())}</div><div class="sf-rain">{resumo_linha(c)}</div></div>
      <div class="sf-temp"><span class="sf-min">{inteiro(c,'min')}</span><span class="sf-max">{inteiro(c,'max')}</span></div>
      </div>""" for i,c in enumerate(cidades))
    return f"""<section id="{cena['id']}" class="scene clip" data-start="{cena['ini']}" data-duration="{p['dur']-cena['ini']}" data-track-index="1" style="background:#0b2131">
      <div class="sf-heading">PREVISÃO PARA <span>{html.escape(data[:5])}</span></div>
      <div class="sf-cols"><span>MÍN</span><span>MÁX</span></div>
      <div class="sf-list">{rows}</div><div class="sf-map" id="{cena['id']}-map"></div>
      <script type="application/json" class="sf-data">{json.dumps(dados,ensure_ascii=False).replace('</','<\\/')}</script>
      </section>"""


CSS = """
.sf-ab{position:absolute;top:250px;left:64px;right:64px}
.sf-ab-tag{display:inline-block;background:#FFD166;color:#10202e;font-family:BarlowC,sans-serif;font-size:50px;line-height:1;padding:10px 20px 8px;border-radius:10px}
.sf-ab-alerta .sf-ab-tag{background:#d63a2f;color:#fff}
.sf-ab-cidade{font-family:BarlowC,sans-serif;line-height:1;margin-top:14px;color:#fff;text-shadow:0 7px 0 #10202e;white-space:nowrap}
.sf-ab-linha{display:flex;align-items:center;gap:34px}
.sf-ab-num{font-family:BarlowC,sans-serif;line-height:.86;color:#FFD166;text-shadow:0 12px 0 #10202e;transform-origin:30% 60%;white-space:nowrap}
.sf-ab-rot{font-family:BarlowC,sans-serif;font-size:72px;line-height:1;color:#fff;text-shadow:0 5px 0 #10202e}
.sf-ab-bairro{font-family:BarlowCB,sans-serif;font-size:38px;color:#d6e6ef;margin-top:8px}
.sf-selos{display:flex;flex-wrap:wrap;gap:12px 14px;margin-top:4px}
.sf-selo{background:#fff;color:#10202e;font-family:BarlowC,sans-serif;font-size:52px;line-height:1;padding:10px 20px 8px;border-radius:12px;border:4px solid #10202e}
.sf-heading{position:absolute;top:250px;left:56px;font-family:BarlowC,sans-serif;font-size:66px;line-height:1}.sf-heading span{color:#72dfc9}
.sf-cols{position:absolute;top:276px;right:70px;display:flex;font-family:BarlowCB,sans-serif;font-size:34px;color:#FFD166}.sf-cols span{width:130px;text-align:right}
.sf-list{position:absolute;left:44px;right:44px;top:332px}
.sf-row{position:relative;display:flex;align-items:center;gap:20px;height:132px;padding:0 26px 0 20px;border-bottom:2px solid #284558;border-radius:16px}
.sf-n{flex:none;width:56px;height:56px;border-radius:28px;background:#102a3c;border:3px solid #7de4cd;color:#fff;font-family:BarlowC,sans-serif;font-size:36px;line-height:50px;text-align:center}
.sf-info{flex:1;min-width:0}
.sf-city{font-family:BarlowC,sans-serif;font-size:58px;line-height:1.05;color:#fff;white-space:nowrap}
.sf-rain{font-family:BarlowCB,sans-serif;font-size:34px;line-height:1.1;color:#bdd6e4;white-space:nowrap}.sf-rain i{font-style:normal;color:#ffd284;margin-left:12px}
.sf-temp{display:flex;align-items:baseline;font-family:BarlowC,sans-serif;line-height:1}.sf-temp span{width:130px;text-align:right}
.sf-min{font-size:62px;color:#9fc3d8}.sf-max{font-size:92px;color:#fff}
.sf-falada{background:#FFD166;z-index:2}
.sf-falada .sf-city,.sf-falada .sf-rain,.sf-falada .sf-rain i,.sf-falada .sf-min,.sf-falada .sf-max{color:#10202e}
.sf-map{position:absolute;left:510px;top:1018px;width:480px;height:480px}
"""

JS = r"""
document.querySelectorAll('.sf-ab').forEach(function(ab){
 var num=ab.querySelector('.sf-ab-num'),ini=parseFloat(ab.getAttribute('data-ini'));
 if(!ab.getAttribute('data-primeira'))tl.fromTo(ab,{opacity:0,y:50},{opacity:1,y:0,duration:.3,ease:'power3.out'},ini+.02);
 tl.fromTo(num,{scale:1},{scale:1.07,duration:.22,repeat:1,yoyo:true,ease:'power2.out',immediateRender:false},ini+.35);
 ab.querySelectorAll('.sf-selo').forEach(function(el){var t=parseFloat(el.getAttribute('data-t'));
  tl.fromTo(el,{opacity:0,y:40,scale:.8},{opacity:1,y:0,scale:1,duration:.28,ease:'back.out(2)'},t);});
 if(ab.getAttribute('data-sai'))tl.to(ab,{opacity:0,y:-40,duration:.2},parseFloat(ab.getAttribute('data-sai'))-.2);
});
document.querySelectorAll('.sf-data').forEach(function(el){
 var data=JSON.parse(el.textContent),scene=el.closest('.scene'),id=scene.id,L=480;
 var selected=data.cities.map(function(c){return c.nome;});
 var features=data.geo.features.filter(function(f){return f.properties.name!=='Angra dos Reis'||selected.includes('Angra dos Reis');});
 var points=[];features.forEach(function(f){var ps=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;ps.forEach(function(p){p.forEach(function(r){points.push.apply(points,r);});});});
 var xs=points.map(function(p){return p[0];}),ys=points.map(function(p){return p[1];});
 var x0=Math.min.apply(null,xs),x1=Math.max.apply(null,xs),y0=Math.min.apply(null,ys),y1=Math.max.apply(null,ys);
 var scale=Math.min((L-20)/((x1-x0)*.925),(L-20)/(y1-y0));
 function xy(p){return [L/2+(p[0]-(x0+x1)/2)*.925*scale,L/2-(p[1]-(y0+y1)/2)*scale];}
 var draw=SVG().addTo('#'+id+'-map').size(L,L),paths={};
 features.forEach(function(f){var polys=f.geometry.type==='Polygon'?[f.geometry.coordinates]:f.geometry.coordinates;
 var d=polys.map(function(poly){return poly.map(function(ring){return 'M'+ring.map(function(p){return xy(p).join(',');}).join(' L')+'Z';}).join(' ');}).join(' ');
 paths[f.properties.name]=draw.path(d).fill(selected.includes(f.properties.name)?'#315d6e':'#182f40').stroke({color:'#7396a5',width:1.6,linejoin:'round'}).node;
 });
 var seats={'Volta Redonda':[-44.1041,-22.5231],'Quatis':[-44.2578,-22.4064],'Barra Mansa':[-44.1712,-22.5441],'Pinheiral':[-44.0022,-22.5136],'Resende':[-44.4468,-22.4686],'Piraí':[-43.8981,-22.6289],'Porto Real':[-44.2947,-22.4189],'Rio Claro':[-44.1400,-22.7203],'Barra do Piraí':[-43.8256,-22.4711],'Itatiaia':[-44.5636,-22.4906],'Valença':[-43.7003,-22.2456],'Angra dos Reis':[-44.3181,-23.0067]};
 var positions=[];
 data.cities.forEach(function(c,k){var actual=xy(seats[c.nome]),pos=actual.slice();
 for(var attempt=0;attempt<30&&positions.some(function(p){return Math.hypot(p[0]-pos[0],p[1]-pos[1])<40;});attempt++){pos[0]=actual[0]+Math.cos(attempt*2.4)*(28+attempt*3);pos[1]=actual[1]+Math.sin(attempt*2.4)*(28+attempt*3);}
 positions.push(pos);draw.line(actual[0],actual[1],pos[0],pos[1]).stroke({color:'#d3eee7',width:1.5});
 draw.circle(36).center(pos[0],pos[1]).fill('#102a3c').stroke({color:'#7de4cd',width:2});draw.text(String(k+1)).font({family:'Poppins',size:22,weight:700}).fill('#ffffff').center(pos[0],pos[1]);
 });
 tl.to('.pupila',{x:0,y:0,duration:.3},data.end-.3);
 tl.fromTo('#'+id+'-map',{opacity:0,y:15},{opacity:1,y:0,duration:.3},data.start);
 tl.fromTo('#'+id+' .sf-row',{opacity:0,x:20},{opacity:1,x:0,duration:.22,stagger:.04},data.start);
 // Cidade falada: a linha e o município acendem, e os números entram com a voz.
 data.moments.forEach(function(m,j){var city=data.cities[m.index],path=paths[city.nome],row=document.getElementById(id+'-row-'+m.index);
 var end=j+1<data.moments.length?data.moments[j+1].time:data.end,pos=positions[m.index],max=row.querySelector('.sf-max'),alvo=max.textContent;
 tl.set(row,{attr:{'class':'sf-row sf-falada'}},m.time);tl.set(row,{attr:{'class':'sf-row'}},end);
 tl.fromTo(row,{scale:1},{scale:1.03,duration:.18,ease:'back.out(3)',immediateRender:false},Math.max(m.time,data.start+.45));
 tl.to(row,{scale:1,duration:.12},Math.max(m.time+.7,end-.12));
 ['.sf-temp','.sf-rain'].forEach(function(s,i){var alvoEl=row.querySelector(s);tl.set(alvoEl,{opacity:0},0);
  tl.fromTo(alvoEl,{opacity:0,x:50},{opacity:1,x:0,duration:.25,ease:'power3.out',immediateRender:false},m.time+.1+i*.45);});
 var valor=parseInt(alvo,10);
 if(!isNaN(valor)){for(var n=6;n>0;n--)tl.set(max,{textContent:(valor-n)+'°'},m.time+.1+(6-n)*.06);tl.set(max,{textContent:alvo},m.time+.46);}
 tl.fromTo(max,{scale:1},{scale:1.25,duration:.16,repeat:1,yoyo:true,ease:'power2.out',immediateRender:false},m.time+.46);
 tl.set(path,{fill:'#FFD166'},m.time);tl.set(path,{fill:'#3f8f86'},end);
 var anel=draw.circle(36).center(pos[0],pos[1]).fill('none').stroke({color:'#ffffff',width:5}).node;
 tl.set(anel,{opacity:0},0);
 tl.fromTo(anel,{attr:{r:18},opacity:1},{attr:{r:70},opacity:0,duration:.8,ease:'power2.out',immediateRender:false},m.time+.05);
 tl.to('.pupila',{x:(pos[0]-L/4)/60,y:-5,duration:.35,ease:'sine.inOut'},m.time);
 if(typeof posarBracoD==='function'&&end-m.time>1.6){posarBracoD('alto',m.time+.05,.3);posarBracoD('repouso',m.time+1.2,.35);}
 });
});
"""


def instalar(namespace):
    original = namespace['compor']
    namespace['FAB']['quadro'] = cena_mapa
    frase = namespace['FAB']['frase']
    namespace['FAB']['frase'] = lambda p, cena, bat: cena_com_numero(p, cena, bat, frase)
    def compor(p):
        page = original(p)
        page = page.replace('</style>', CSS + '\n</style>', 1)
        page = page.replace('<script src="assets/vendor/gsap.min.js"></script>', '<script src="assets/vendor/gsap.min.js"></script><script src="assets/svg.min.js"></script>', 1)
        marker = 'window.__timelines["main"] = tl;'
        if page.count(marker) != 1:
            raise ValueError('Timeline do motor mudou; revisar integração do mapa')
        return page.replace(marker, JS + '\n' + marker, 1)
    namespace['compor'] = compor
