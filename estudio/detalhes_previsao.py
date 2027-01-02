"""Detalhes opcionais: nunca converter falta de dados em ausência de chuva."""
import math

PERIODOS = ('madrugada', 'manhã', 'tarde', 'noite')

def numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def detalhes(resposta, indice):
    daily = resposta['daily']
    data = daily['time'][indice]
    hourly = resposta.get('hourly') or {}
    tempos = hourly.get('time') or []
    chuva = hourly.get('precipitation') or []
    # Horários locais explícitos; MET convertido usa posições horárias locais.
    if tempos:
        valores = {int(t[11:13]): v for t,v in zip(tempos,chuva) if t[:10] == data}
    else:
        valores = dict(enumerate(chuva[indice*24:(indice+1)*24]))
    saida = {'comparacao_referencia': 'hoje' if indice > 0 else 'ontem'}
    if len(valores)==24 and all(numero(v) and v>=0 for v in valores.values()):
        totais = {nome: round(sum(valores[h] for h in range(i*6,i*6+6)),2) for i,nome in enumerate(PERIODOS)}
        ativos = [nome for nome in PERIODOS if totais[nome]>=.5]
        saida['periodos'] = totais
        saida['chuva_periodo'] = ' / '.join(ativos).upper() if ativos else 'SEM CHUVA SIGNIFICATIVA'
        prep={'madrugada':'de madrugada','manhã':'pela manhã','tarde':'à tarde','noite':'à noite'}
        saida['chuva_fala'] = 'Chuva ' + ' e '.join(filter(None, [', '.join(prep[n] for n in ativos[:-1]), prep[ativos[-1]]])) if ativos else 'Sem chuva significativa prevista'
    atual = daily['temperature_2m_max'][indice]
    anterior = daily['temperature_2m_max'][indice-1] if indice else resposta.get('max_ontem')
    if numero(atual) and numero(anterior):
        saida.update(max_referencia=anterior, delta_max=round(atual-anterior,1))
    return saida
