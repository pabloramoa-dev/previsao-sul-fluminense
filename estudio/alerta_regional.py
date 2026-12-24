"""Entrada do mesmo estúdio Bira/Bia, exclusiva para previsão corroborada."""
import json
from datetime import datetime
from pathlib import Path
from tools.areas_alagamento import resumo, cidades_com_chuva_intensa

CTA_PREVISAO = "Digite o nome da sua cidade aqui embaixo que eu te envio a previsão atualizada."   # fala final da rede (24/12/2026)
CTA_TELA = "DIGITE SUA CIDADE"

NOMES = {'temporal': 'risco de temporal', 'chuva': 'chuva intensa',
         'granizo': 'possibilidade de granizo', 'vento': 'ventos fortes', 'ciclone': 'aviso de ciclone'}

def preparar_boletim(rel, personagem, destino):
    if rel.get('modo') == 'aviso_oficial_regional':
        return preparar_avisos_regionais(rel, destino)
    if rel.get('modo') == 'aviso_oficial_defesa_civil':
        return preparar_defesa_civil(rel, destino)
    if rel.get('modo') == 'aviso_oficial_inmet':
        return preparar_aviso_oficial(rel, destino)
    if not rel.get('publicar') or not rel.get('eventos'):
        raise ValueError('Sem evento confirmado nos dois modelos')
    e = rel['eventos'][0]
    inicio, fim = [datetime.fromisoformat(e[k]) for k in ('inicio', 'fim')]
    janela = f"de {inicio:%d/%m às %Hh} até {fim:%d/%m às %Hh}"
    abertura = f"Atenção, {e['local']}! Há previsão de {NOMES[e['tipo']]} {janela}."
    detalhe = (f"Os modelos indicam até {e['valor']:g} {e['unidade']}."
               if e['tipo'] in ('vento', 'chuva') else
               'A previsão indica esse risco para a cidade.')
    # Nunca apresentar previsão como ocorrência garantida ou aviso oficial.
    fechamento = 'É uma previsão, não uma certeza. Acompanhe os avisos da Defesa Civil.'
    def batida(tipo, fala, **dados):
        return dict(tipo=tipo, fala=fala, legenda=fala, dados=dados)
    batidas = [batida('frase', abertura),
               batida('alerta', detalhe, titulo=NOMES[e['tipo']], detalhe=e['local'])]
    # Só nomear bairros quando houver CHUVA INTENSA confirmada na mesma cidade
    # pelos dois modelos (não basta WMO de tempestade ou chuva em outra cidade).
    cidades_chuva = cidades_com_chuva_intensa(rel['eventos'])
    if e['local'] in cidades_chuva:
        trechos = resumo(e['local'], grupos=1, locais_por_grupo=2)
        if trechos:
            batidas.append(batida('frase',
                f"Atenção em {e['local']}: {trechos}. "
                "São áreas com histórico de alagamento, não uma cheia confirmada."))
    batidas += [batida('frase', fechamento),
                batida('cta', CTA_PREVISAO, chamada=CTA_TELA)]
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    linhas = [abertura, detalhe, fechamento, '', 'Outras previsões corroboradas:']
    # Resumir por cidade para evitar legendas com dezenas de linhas duplicadas
    # e respeitar o limite de 2.200 caracteres do Instagram.
    por_cidade = {}
    for ev in rel['eventos']:
        tipos = por_cidade.setdefault(ev['local'], [])
        if ev['tipo'] not in tipos:
            tipos.append(ev['tipo'])
    for nome, tipos in por_cidade.items():
        principais = ', '.join(NOMES[t] for t in tipos[:2])
        extra = f" (+{len(tipos)-2} outros sinais)" if len(tipos) > 2 else ""
        linhas.append(f"{nome}: {principais}{extra}")
    # Legenda: explicitar rios/bairros por MUNICÍPIO, sem misturar com a previsão
    # de outra cidade e sem prometer que haverá alagamento.
    if cidades_chuva:
        linhas += ['', 'Áreas historicamente afetadas ou suscetíveis a cheias (atenção preventiva):']
        por_cidade = list(dict.fromkeys(ev['local'] for ev in rel['eventos']
                                       if ev['local'] in cidades_chuva))
        for nome in por_cidade[:6]:
            trecho = resumo(nome, grupos=2, locais_por_grupo=3)
            if trecho:
                linhas.append(f"{nome}: {trecho}.")
        if len(por_cidade) > 6:
            linhas.append('Outros municípios também têm chuva intensa prevista; consulte a Defesa Civil local.')
        linhas.append('São históricos/pontos de atenção, NÃO alagamentos confirmados nem previsão por bairro.')
    oficiais = rel.get('avisos_oficiais_correspondentes', [])
    if oficiais:
        linhas += ['', 'Avisos oficiais válidos para os eventos citados:']
        linhas += [f"INMET: {a['evento']} — municípios: {', '.join(a['cidades'])} — válido até {a['fim']}. {a['url']}" for a in oficiais[:2]]
    linhas += ['', f"Consulta: {rel['emitido_em']}",
               'Fontes: modelos DWD ICON e NOAA GFS via Open-Meteo.',
               'Consulta complementar: INMET e CEMADEN-RJ/Defesa Civil.',
               '@previsaosulflu #SulFluminense #PrevisãoDoTempo']
    (destino/'LEGENDA.txt').write_text('\n'.join(linhas), encoding='utf-8')
    bloco = {'date': rel['data'], 'locations': []}
    # Sem painel de temperaturas: o plantão só mostra o evento comprovado na previsão.
    cidades = [{'nome': e['local'], 'cond': 'chuva'}]
    return {'forecast': {'today': bloco, 'tomorrow': bloco}}, cidades, batidas

def preparar_ciclone_oficial(rel, destino):
    """Roteiro restrito ao texto e validade de um aviso INMET sobre ciclone."""
    aviso = rel['aviso_oficial']
    if aviso.get('tipo') != 'ciclone' or aviso.get('fonte') != 'INMET':
        raise ValueError('Ausência de aviso oficial de ciclone')
    inicio = datetime.fromisoformat(aviso['inicio'])
    fim = datetime.fromisoformat(aviso['fim'])
    locais = ', '.join(aviso['cidades'][:5])
    lista_completa = ', '.join(aviso['cidades'])
    abertura = (f"Atenção, Sul Fluminense! O INMET emitiu aviso de "
                f"{aviso['evento'].lower()} para municípios da região.")
    detalhe = (f"O aviso inclui {locais}, com validade de "
               f"{inicio:%d/%m às %Hh} até {fim:%d/%m às %Hh}. "
               "A presença do fenômeno e seus efeitos não são uniformes.")
    cautela = ("Confira as orientações do INMET e da Defesa Civil. "
               "Evite áreas expostas a ventos intensos e não atravesse locais alagados.")
    fecho = CTA_PREVISAO
    def b(tipo, fala, **dados):
        return {'tipo':tipo, 'fala':fala, 'legenda':fala, 'dados':dados}
    batidas = [b('frase',abertura),
               b('alerta',detalhe,titulo='AVISO OFICIAL DE CICLONE',detalhe=locais),
               b('frase',cautela),b('cta',fecho,chamada=CTA_TELA)]
    destino = Path(destino)
    destino.mkdir(parents=True,exist_ok=True)
    legenda = ('AVISO OFICIAL INMET — CICLONE | SUL FLUMINENSE\\n\\n'
               + '\\n\\n'.join([abertura,detalhe,cautela,fecho])
               + f"\\n\\nFonte: {aviso['url']} | Emitido: {aviso['emitido_em']}"
               + '\\nPrevisão de risco, não confirmação de impacto em cada cidade.'
               + '\\n@previsaosulflu #AlertaMeteorologico')
    legenda += '\n\nMunicípios sob aviso: ' + lista_completa
    (destino/'LEGENDA.txt').write_text(legenda,encoding='utf-8')
    bloco = {'date':rel['data'],'locations':[]}
    return {'forecast':{'today':bloco,'tomorrow':bloco}}, [], batidas

def preparar_aviso_oficial(rel, destino):
    """Plantão dedicado ao aviso público e válido do INMET, sem inferir ocorrência certa."""
    if not rel.get('publicar') or not rel.get('aviso_oficial'):
        raise ValueError('Sem aviso oficial válido')
    aviso = rel['aviso_oficial']
    if aviso.get('tipo') == 'ciclone':
        return preparar_ciclone_oficial(rel, destino)
    fim = datetime.fromisoformat(aviso['fim'])
    if aviso.get('fonte') != 'INMET' or aviso.get('evento') != 'Tempestade':
        raise ValueError('Tipo de comunicado não permitido')
    if not rel.get('oficiais', {}).get('completa'):
        raise ValueError('Fontes oficiais incompletas')
    hora = fim.strftime('%Hh%M')
    nomes = aviso['cidades']
    if not nomes:
        raise ValueError('Aviso sem municípios confirmados')
    if aviso.get('severidade') != 'Moderate':
        raise ValueError('Roteiro amarelo não corresponde à severidade oficial')
    abertura = (f"Atenção, Sul Fluminense! O INMET mantém alerta amarelo de tempestade "
                f"válido hoje até as {hora}. O aviso inclui {', '.join(nomes[:4])}.")
    detalhe = ("Segundo o INMET, existe possibilidade de chuva entre 20 e 30 milímetros por hora, "
               "ventos de 40 a 60 quilômetros por hora e queda de granizo.")
    cautela = ("O nível amarelo indica perigo potencial. Não significa temporal certo em toda a região. "
               "Durante rajadas, evite ficar sob árvores e acompanhe a Defesa Civil.")
    fecho = CTA_PREVISAO
    def b(tipo, fala, **dados):
        return {'tipo': tipo, 'fala': fala, 'legenda': fala, 'dados': dados}
    # Rodízio editorial ENTRE municípios cobertos pelo aviso; a escolha não
    # significa maior risco na cidade sorteada. Uma área por vídeo para ser curto.
    municipio_foco = nomes[int(rel['data'][-2:]) % len(nomes)]
    trecho_foco = resumo(municipio_foco, grupos=1, locais_por_grupo=2)
    contexto = (f"Em {municipio_foco}, atenção a {trecho_foco}. "
                "É histórico de alagamento, não cheia confirmada. Outros locais na legenda.")
    batidas = [b('frase', abertura), b('alerta', detalhe, titulo='ALERTA AMARELO DO INMET',
                 detalhe='RISCO DE TEMPESTADE'),
               b('frase', contexto),
               b('frase', cautela), b('cta', fecho, chamada=CTA_TELA)]
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    cidades = ', '.join(aviso['cidades'])
    legenda = (f"ALERTA AMARELO DO INMET — SUL FLUMINENSE | {rel['data']}\n\n"
               f"O INMET mantém aviso de perigo potencial de tempestade até {hora} de hoje "
               f"para: {cidades}.\n\n"
               "Possibilidade de chuva entre 20 e 30 mm/h (até 50 mm/dia), rajadas de 40 a 60 km/h "
               "e queda de granizo. Isto NÃO significa que esses fenômenos ocorrerão em todas as cidades.\n\n"
               "Não se abrigue debaixo de árvores em caso de rajadas. Em emergência: Defesa Civil 199 e Bombeiros 193.\n"
               f"Fonte: INMET — {aviso['url']}. Emissão do boletim: {aviso['emitido_em']}. "
               "Este comunicado informa um AVISO OFICIAL, não uma concordância de dois modelos numéricos.\n"
               "@previsaosulflu #AlertaDeTempestade #SulFluminense")
    # Apenas os municípios COBERTOS pelo aviso oficial, e como histórico.
    historicos = [f"{nome}: {resumo(nome, grupos=2, locais_por_grupo=3)}."
                  for nome in nomes[:4] if resumo(nome)]
    if historicos:
        legenda += ("\n\nPONTOS HISTORICAMENTE AFETADOS OU SUSCETÍVEIS A ALAGAMENTOS:\n"
                    + "\n".join(historicos)
                    + "\nAtenção preventiva: NÃO há confirmação de transbordamento nesses locais."
                    + "\nAcompanhe orientações oficiais e não atravesse ruas alagadas.")
    (destino/'LEGENDA.txt').write_text(legenda, encoding='utf-8')
    bloco = {'date': rel['data'], 'locations': []}
    return {'forecast': {'today': bloco, 'tomorrow': bloco}}, [], batidas

def preparar_defesa_civil(rel, destino):
    aviso = rel['aviso_oficial']
    if not rel.get('publicar') or aviso.get('fonte') != 'Defesa Civil' or not aviso.get('cidades'):
        raise ValueError('Aviso oficial da Defesa Civil inválido')
    inicio, fim = (datetime.fromisoformat(aviso[k]) for k in ('inicio','fim'))
    nomes = aviso['cidades']
    nivel = {'Minor':'baixo','Moderate':'moderado','Severe':'severo','Extreme':'extremo'}.get(aviso.get('severidade'),'oficial')
    evento = aviso['evento']
    locais = ', '.join(nomes[:5])
    periodo = f"de {inicio:%d/%m às %H:%M} até {fim:%d/%m às %H:%M}"
    abertura = f"Atenção, {locais}! A Defesa Civil emitiu aviso de {evento.lower()}, nível {nivel}."
    detalhe = f"O aviso vale {periodo}. Não significa ocorrência confirmada."
    cautela = (aviso.get('instrucoes') or "Acompanhe as orientações da Defesa Civil.")[:350]
    fecho = "Em emergência, ligue 199 ou 193. " + CTA_PREVISAO
    def b(tipo, fala, **dados):
        return {'tipo':tipo,'fala':fala,'legenda':fala,'dados':dados}
    batidas = [b('frase',abertura), b('alerta',detalhe,titulo='AVISO DEFESA CIVIL',detalhe=locais),
               b('frase',cautela), b('cta',fecho,chamada=CTA_TELA)]
    destino = Path(destino)
    destino.mkdir(parents=True,exist_ok=True)
    legenda = f"AVISO OFICIAL DEFESA CIVIL — {evento} | {nivel}. Validade {periodo}. Municípios: " + ', '.join(nomes)
    legenda += "\n\n" + cautela + "\nFonte: " + aviso['url'] + "\nEmergências: 199 e 193. @previsaosulflu"
    (destino/'LEGENDA.txt').write_text(legenda,encoding='utf-8')
    bloco = {'date':rel['data'],'locations':[]}
    return {'forecast':{'today':bloco,'tomorrow':bloco}}, [], batidas

def preparar_avisos_regionais(rel, destino):
    """Plantão oficial: padrão aprovado com painel e lista nominal."""
    avisos = rel.get('avisos_novos', [])
    if not rel.get('publicar') or not avisos:
        raise ValueError('Sem aviso oficial novo')
    from padrao_alertas import montar, nomes_unicos
    from zoneinfo import ZoneInfo
    tz=ZoneInfo("America/Sao_Paulo")
    agora=datetime.fromisoformat(rel["emitido_em"]) if rel.get("emitido_em") else datetime.now(tz)
    batidas,legenda,lista=montar(avisos,"Sul Fluminense","@previsaosulflu",agora,tz)
    # Ocorrência noticiada e verificada editorialmente: não confundir com previsão.
    ocorrencias=rel.get("ocorrencias_confirmadas", [])
    if ocorrencias:
        for o in reversed(ocorrencias):
            fala=o["fala"]
            batidas.insert(0,dict(tipo="alerta",fala=fala,legenda=fala,quem="bia",
                dados=dict(titulo=o["titulo"],detalhe=o["cidade"],grau_alerta="ATENÇÃO",
                           fonte_painel=o["fonte"],validade_painel="REGISTRO DE "+o["data"][8:10]+"/"+o["data"][5:7],
                           extras_painel=[],tema="inundacao",estado_aviso="OCORRÊNCIA")))
            nota="\n"+o["fala"]+" Fonte: "+o["url"]
            if len(legenda+nota)<=2200: legenda+=nota
        for i,b in enumerate(batidas):
            b["quem"]="bia" if i%2==0 else "bira"
    # Convite à colaboração, sem incentivar exposição a áreas de risco.
    if any(a.get("tipo") in {"inundacao", "alagamento", "enxurrada", "chuva", "temporal", "deslizamento", "granizo", "vento", "tornado", "ciclone"} for a in avisos):
        convite = ("Tem fotos ou vídeos da situação? Envie pelo direct com a cidade e o bairro. "
                   "Podemos publicar com sua autorização. Não se coloque em risco.")
        batidas.append(dict(tipo="alerta", fala=convite, legenda=convite,
                            quem="bira" if batidas[-1].get("quem")=="bia" else "bia",
                            dados=dict(titulo="ENVIE SUA FOTO OU VÍDEO",
                                       detalhe="DIRECT · CIDADE E BAIRRO",
                                       extras_painel=[])))
        complemento = ("\nEnvie fotos ou vídeos pelo Direct de @previsaosulflu, com cidade e bairro. "
                       "Publicação somente com autorização. Não se exponha a riscos.")
        if len(legenda+complemento)<=2200:
            legenda+=complemento
    # Depois das orientações e da colaboração segura, o convite sempre encerra o vídeo.
    batidas.append(dict(tipo="cta", fala=CTA_PREVISAO, legenda=CTA_PREVISAO,
                        quem="bira" if batidas[-1].get("quem")=="bia" else "bia",
                        dados=dict(chamada=CTA_TELA)))
    destino=Path(destino)
    destino.mkdir(parents=True,exist_ok=True)
    (destino/'LEGENDA.txt').write_text(legenda,encoding='utf-8')
    (destino/'LISTA_COMPLETA.txt').write_text(lista,encoding='utf-8')
    bloco={'date':rel['data'],'locations':[]}
    cidades=[{'nome':c,'cond':'chuva'} for c in nomes_unicos(n for a in avisos for n in a['cidades'])]
    return {'forecast':{'today':bloco,'tomorrow':bloco}},cidades,batidas
