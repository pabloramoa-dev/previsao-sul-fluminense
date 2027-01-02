"""Comparação da máxima com o dia anterior.

O período da chuva (madrugada, manhã, tarde, noite) saiu em 02/01/2027: erra muito
e tira a credibilidade do canal. O boletim informa só se chove e quanto no dia.
"""
import math

def numero(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def detalhes(resposta, indice):
    daily = resposta['daily']
    saida = {'comparacao_referencia': 'hoje' if indice > 0 else 'ontem'}
    atual = daily['temperature_2m_max'][indice]
    anterior = daily['temperature_2m_max'][indice-1] if indice else resposta.get('max_ontem')
    if numero(atual) and numero(anterior):
        saida.update(max_referencia=anterior, delta_max=round(atual-anterior,1))
    return saida
