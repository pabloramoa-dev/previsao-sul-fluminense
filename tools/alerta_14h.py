"""Aviso oficial validado basta; previsão sem aviso exige dois modelos e fontes completas."""
import argparse
import hashlib
import json
import math
import os
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
from src.clima import CIDADES, _get_json, FORECAST_URL
from politica_alertas import filtrar_oficiais as _pol_oficiais, filtrar_modelos as _pol_modelos

TZ = ZoneInfo('America/Sao_Paulo')
MODELOS = ('icon_seamless', 'gfs_seamless')
CAMPOS = ('precipitation', 'wind_gusts_10m', 'weather_code')
NOMES = {'temporal': 'risco de temporal', 'chuva': 'chuva intensa',
         'granizo': 'possibilidade de granizo', 'vento': 'ventos fortes'}

def horas(payload, agora):
    h = payload['hourly']
    unidades = payload['hourly_units']
    if unidades.get('precipitation') != 'mm' or unidades.get('wind_gusts_10m') != 'km/h':
        raise ValueError('Unidades meteorológicas inesperadas')
    inicio = agora.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
    linhas = {}
    for i, s in enumerate(h['time']):
        t = datetime.fromisoformat(s).replace(tzinfo=TZ)
        if inicio <= t < inicio + timedelta(hours=24):
            valores = [h[k][i] for k in CAMPOS]
            if any(v is None or not math.isfinite(float(v)) or float(v) < 0 for v in valores):
                raise ValueError('Dado ausente ou inválido; não publicar')
            linhas[t] = dict(zip(CAMPOS, valores))
    if len(linhas) != 24:
        raise ValueError('Previsão incompleta para as próximas 24 horas')
    return linhas

def sinais(linhas):
    resultado = []
    for t, r in sorted(linhas.items()):
        def add(tipo, valor, unidade, janela=1):
            resultado.append(dict(tipo=tipo, inicio=(t-timedelta(hours=1)).isoformat(),
                                  fim=(t+timedelta(hours=janela-1)).isoformat(),
                                  valor=round(valor, 1), unidade=unidade))
        if r['weather_code'] in (95, 96, 99): add('temporal', r['weather_code'], 'WMO')
        if r['weather_code'] in (96, 99): add('granizo', r['weather_code'], 'WMO')
        if r['wind_gusts_10m'] >= 60: add('vento', r['wind_gusts_10m'], 'km/h')
        if r['precipitation'] >= 20: add('chuva', r['precipitation'], 'mm em 1h')
        for n, limite in ((3, 30), (24, 50)):
            janela = [linhas.get(t+timedelta(hours=i)) for i in range(n)]
            if all(janela):
                mm = sum(x['precipitation'] for x in janela)
                if mm >= limite: add('chuva', mm, f'mm em {n}h', n)
    return resultado

def confirmar(a, b, cidade):
    confirmados = []
    for e in a:
        pares = [f for f in b if f['tipo'] == e['tipo'] and f['unidade'] == e['unidade']
                 and max(e['inicio'], f['inicio']) < min(e['fim'], f['fim'])]
        if pares:
            f = max(pares, key=lambda x: x['valor'])
            confirmados.append(dict(e, local=cidade, modelos=list(MODELOS),
                                    valor=min(e['valor'], f['valor']),
                                    evidencias=[e, f]))
    return confirmados

def avisos_painel_hidrologico(oficiais, agora, cidades):
    """Status oficial ALTO/MUITO ALTO, não CAP nem prova de transbordamento.
    O fim é apenas o prazo interno de frescor da consulta, nunca validade oficial.
    """
    fonte = oficiais.get('fontes', {}).get('risco_hidrologico', {})
    if fonte.get('status') != 'ok':
        return []
    permitidas = {c['nome'].casefold(): c['nome'] for c in cidades}
    saida = []
    for row in fonte.get('dados', []):
        nivel = str(row.get('nivel', '')).strip().upper()
        nome = permitidas.get(str(row.get('local', '')).casefold())
        if nivel not in ('ALTO', 'MUITO ALTO') or not nome:
            continue
        try:
            atualizado = datetime.fromisoformat(row['atualizado_em_local'])
            if atualizado.tzinfo is None:
                atualizado = atualizado.replace(tzinfo=TZ)
        except (ValueError, KeyError, TypeError):
            continue
        if not timedelta(0) <= agora-atualizado <= timedelta(hours=72):
            continue
        dia = atualizado.astimezone(TZ).date().isoformat()
        saida.append(dict(id=f'painel-hidro:{nome}:{nivel}:{dia}', fonte='Defesa Civil',
            url='https://painelcemadenrj.defesacivil.rj.gov.br/monitoramento/v2/municipio/?action=2',
            tipo='inundacao', evento='Risco hidrológico '+nivel.lower(),
            severidade='Extreme' if nivel=='MUITO ALTO' else 'Severe',
            cidades=[nome], inicio=atualizado.isoformat(),
            fim=(agora+timedelta(hours=2)).isoformat(), emitido_em=atualizado.isoformat(),
            observacao_painel=True, nivel_painel=nivel, validade_explicita=False,
            descricao='Status atual do painel Cemaden-RJ. Risco não comprova ocorrência.',
            instrucoes='Evite margens de rios e áreas alagadas; siga a Defesa Civil.'))
    return saida

def chave_aviso(a):
    if a.get('observacao_painel'):
        # Não repetir a mesma categoria no mesmo dia de atualização.
        return hashlib.sha256(a['id'].encode()).hexdigest()[:24]
    material = [a['fonte'], a['id'], a['tipo'], a.get('severidade'),
                sorted(a['cidades']), a['inicio'], a['fim']]
    return hashlib.sha256(json.dumps(material, ensure_ascii=False).encode()).hexdigest()[:24]

def verificar(agora=None):
    agora = agora or datetime.now(TZ)
    from tools.avisos_oficiais import coletar, correspondentes
    # Cobertura oficial ampliada: toda a bacia do Médio Paraíba do Sul,
    # além de Angra dos Reis, sem alterar a coleta numérica das dez cidades.
    # Referência: https://www.cbhmedioparaiba.org.br/area-atuacao.php
    extras = ('Valença', 'Rio das Flores', 'Comendador Levy Gasparian',
              'Vassouras', 'Miguel Pereira', 'Paty do Alferes', 'Paraíba do Sul',
              'Três Rios', 'Mendes', 'Angra dos Reis')
    cidades_oficiais = CIDADES + [{'nome': nome} for nome in extras
                                 if nome not in {c['nome'] for c in CIDADES}]
    oficiais = coletar(cidades_oficiais, agora)
    # CAP oficial válido basta; falhas de outras fontes não anulam o comunicado.
    avisos = []
    for fonte in ('defesa_civil', 'inmet'):
        for a in oficiais['fontes'].get(fonte, {}).get('dados', []):
            if not a.get('id') or not a.get('cidades') or datetime.fromisoformat(a['fim']) <= agora:
                continue
            if datetime.fromisoformat(a['inicio']) > agora + timedelta(hours=24):
                continue
            a = dict(a, chave=chave_aviso(a))
            if not any(v['chave'] == a['chave'] for v in avisos):
                avisos.append(a)
    avisos, _motivo_politica = _pol_oficiais(avisos, agora)
    # Um CAP de inundação vigente tem prioridade sobre o status da mesma cidade.
    cobertas = {n.casefold() for a in avisos if a['tipo'] in ('inundacao','alagamento','enxurrada')
                for n in a['cidades']}
    # Painéis sem validade explícita permanecem apenas como contexto.
    avisos.sort(key=lambda a: (a['fonte'] != 'Defesa Civil',
        -{'Extreme': 4, 'Severe': 3, 'Moderate': 2, 'Minor': 1}.get(a.get('severidade'), 0), a['inicio'], a['chave']))
    if avisos or os.getenv('SULFLU_SOMENTE_OFICIAL') == '1':
        estado_path = Path('data/alertas_14h_publicados.json')
        estado = json.loads(estado_path.read_text()) if estado_path.exists() else {}
        ja_publicados = {k for r in estado.values() if isinstance(r, dict) and r.get('REELS') and r.get('STORIES')
                         for k in r.get('avisos_chaves', [])}
        novos = [a for a in avisos if a['chave'] not in ja_publicados]
        # Retomar primeiro um lote parcial exatamente igual, se ainda válido.
        for r in estado.values():
            if not isinstance(r, dict) or (r.get('REELS') and r.get('STORIES')):
                continue
            pendentes = set(r.get('avisos_chaves', []))
            if pendentes and pendentes <= {a['chave'] for a in novos}:
                novos = [a for a in novos if a['chave'] in pendentes]
                break
        from alerta_amanha import completar      # opcional: sem ele o alerta sai igual
        novos = completar(novos, agora, [{'name': c['nome'], 'latitude': c['lat'], 'longitude': c['lon']} for c in CIDADES])
        chaves = sorted(a['chave'] for a in novos)
        chave = 'alerta-diario-' + agora.astimezone(TZ).date().isoformat()
        eventos = [dict(tipo=a['tipo'], local=a['cidades'][0], inicio=a['inicio'],
                       fim=a['fim'], aviso_id=a['id']) for a in novos]
        # Registro editorial verificado, limitado ao dia da ocorrência.
        arquivo = Path('data/ocorrencias_editoriais.json')
        ocorrencias = []
        if arquivo.exists():
            for o in json.loads(arquivo.read_text(encoding='utf-8')):
                if o.get('data') == agora.date().isoformat() and any(
                        o.get('cidade') in a['cidades'] and a['tipo'] in ('inundacao','alagamento','enxurrada')
                        for a in novos):
                    ocorrencias.append(o)
        return dict(emitido_em=agora.isoformat(), data=agora.date().isoformat(),
                    ocorrencias_confirmadas=ocorrencias,
                    fonte=novos[0]['url'] if novos else '', modelos=[], eventos=eventos,
                    publicar=bool(novos), modo='aviso_oficial_regional',
                    aviso_oficial=novos[0] if novos else None, avisos_novos=novos,
                    chave_publicacao=chave, avisos_chaves=chaves,
                    cidades_consultadas=len(cidades_oficiais), oficiais=oficiais,
                    avisos_oficiais_correspondentes=novos)
    respostas = {}
    for modelo in MODELOS:
        respostas[modelo] = _get_json(FORECAST_URL, {
            'latitude': ','.join(str(c['lat']) for c in CIDADES),
            'longitude': ','.join(str(c['lon']) for c in CIDADES),
            'hourly': ','.join(CAMPOS), 'models': modelo,
            'timezone': 'America/Sao_Paulo', 'forecast_days': 3,
            'wind_speed_unit': 'kmh', 'precipitation_unit': 'mm'})
        if not isinstance(respostas[modelo], list) or len(respostas[modelo]) != len(CIDADES):
            raise ValueError('Cobertura regional incompleta')
    eventos = []
    for i, cidade in enumerate(CIDADES):
        a, b = [sinais(horas(respostas[m][i], agora)) for m in MODELOS]
        eventos += confirmar(a, b, cidade['nome'])
    prioridade = {'granizo': 4, 'temporal': 3, 'chuva': 2, 'vento': 1}
    eventos.sort(key=lambda e: (-prioridade[e['tipo']], -e['valor'], e['inicio']))
    eventos = _pol_modelos(eventos, agora)
    # Um aviso CAP de ciclone vigente na área pode fundamentar o plantão
    # independentemente dos modelos; nunca deduzir ciclone a partir de vento.
    aviso_ciclone = next((a for a in oficiais['fontes']['inmet']['dados']
        if a.get('tipo') == 'ciclone' and a.get('fonte') == 'INMET'
        and a.get('cidades') and datetime.fromisoformat(a['fim']) > agora
        and datetime.fromisoformat(a['inicio']) <= agora + timedelta(hours=24)), None)
    if aviso_ciclone:
        eventos.insert(0, dict(tipo='ciclone', local=aviso_ciclone['cidades'][0],
            inicio=aviso_ciclone['inicio'], fim=aviso_ciclone['fim'],
            aviso_id=aviso_ciclone['id']))
    # Um plantão por dia, foco no evento mais relevante; demais locais na legenda.
    return dict(emitido_em=agora.isoformat(), data=agora.date().isoformat(),
                fonte=FORECAST_URL, modelos=list(MODELOS), eventos=eventos,
                publicar=bool(eventos) and oficiais['completa'],
                modo='aviso_oficial_inmet' if aviso_ciclone else 'dois_modelos',
                aviso_oficial=aviso_ciclone, cidades_consultadas=len(CIDADES),
                oficiais=oficiais, avisos_oficiais_correspondentes=([aviso_ciclone] if aviso_ciclone else correspondentes(eventos, oficiais)))

def validar(relatorio, agora=None):
    agora = agora or datetime.now(TZ)
    emitido = datetime.fromisoformat(relatorio['emitido_em'])
    if not timedelta(0) <= agora-emitido <= timedelta(hours=2):
        raise ValueError('Consulta vencida; publicação bloqueada')
    if relatorio.get('modo') not in ('aviso_oficial_defesa_civil', 'aviso_oficial_regional') and relatorio.get('oficiais') and not relatorio['oficiais']['completa']:
        raise ValueError('Consulta oficial incompleta; publicação bloqueada')
    if not relatorio.get('publicar') or not relatorio.get('eventos'):
        raise ValueError('Sem previsão corroborada; publicação bloqueada')
    if relatorio.get('modo') == 'aviso_oficial_regional':
        avisos = relatorio.get('avisos_novos', [])
        if not avisos or any(a.get('fonte') not in ('Defesa Civil','INMET') or not a.get('cidades')
                or datetime.fromisoformat(a['fim']) <= agora for a in avisos):
            raise ValueError('Aviso oficial ausente ou expirado')
    elif datetime.fromisoformat(relatorio['eventos'][0]['fim']) <= agora:
        raise ValueError('Todos os eventos já passaram')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--saida', default='saida/alertas/consulta.json')
    a = ap.parse_args()
    p = Path(a.saida)
    p.parent.mkdir(parents=True, exist_ok=True)
    rel = verificar()
    p.write_text(json.dumps(rel, ensure_ascii=False, indent=2))
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f"publicar={str(rel['publicar']).lower()}\n")
    fontes = rel['oficiais']['fontes']
    indisponiveis = [nome for nome, fonte in fontes.items() if fonte.get('status') != 'ok']
    oficial = rel.get('modo') == 'aviso_oficial_regional'
    motivo = ('aviso_oficial_validado' if oficial else 'risco_corroborado_por_dois_modelos') if rel['publicar'] else (
        'sem_aviso_oficial_novo' if oficial else
        'consulta_oficial_incompleta' if indisponiveis else 'sem_risco_corroborado')
    print(json.dumps({
        'publicar': rel['publicar'], 'eventos': len(rel['eventos']),
        'modo': rel.get('modo'), 'motivo': motivo,
        'cidades_consultadas': rel['cidades_consultadas'],
        'modelos_consultados': rel.get('modelos', []),
        'fontes': {nome: {'status': fonte.get('status'), 'erro': fonte.get('erro')}
                   for nome, fonte in fontes.items()},
        'avisos': [{k: a.get(k) for k in ('id', 'fonte', 'tipo', 'cidades', 'inicio', 'fim', 'url')}
                   for a in rel.get('avisos_oficiais_correspondentes', [])],
    }, ensure_ascii=False))

if __name__ == '__main__': main()
