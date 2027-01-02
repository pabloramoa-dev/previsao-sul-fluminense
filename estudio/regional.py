"""Boletins regionais de 6h e 18h, com destaque rotativo entre cinco cidades."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from num2words import num2words
from coletar_tempo import ANGRA_DOS_REIS, MAIORES, CIDADES, CIDADE_FIXA_DIARIA, DIAS_ANGRA
from bairros_foco import bairro_do_dia

TZ = ZoneInfo("America/Sao_Paulo")


def gancho_info(locs, data, quando, *, ancora=None, canal=""):
    """Seleciona fatos por impacto; calendário só varia alternativas igualmente úteis."""
    from datetime import date
    from math import isfinite
    def v(c, *keys):
        return next((c[k] for k in keys if isinstance(c.get(k), (int, float))
                     and not isinstance(c[k], bool) and isfinite(c[k])), None)
    def nome(c):
        return c.get("name") or c.get("nome") or c.get("point")
    def fmt(x):
        return f"{x:g}".replace(".", ",")
    try:
        alvo = date.fromisoformat(str(data)[:10]).toordinal()
        noite = int(quando == "amanhã")
        slot = (alvo - noite) * 2 + noite + sum(map(ord, canal))
    except (TypeError, ValueError):
        slot = 0
    fatos = []
    def add(score, c, texto, numero, tema, sub):
        fatos.append((score, c is ancora, {"fala": texto, "numero": numero,
                      "tema": tema, "sub": sub, "local": nome(c)}))
    for c in locs:
        n = nome(c)
        if not n:
            continue
        mx, mn = v(c, "max_c", "max"), v(c, "min_c", "min")
        mm = v(c, "rain_mm", "chuva_mm")
        prob = v(c, "rain_probability_pct", "rain_pct", "prob_chuva")
        raj = v(c, "wind_gust_max_kmh", "gust_kmh", "wind_gust_kmh", "rajada_kmh")
        um = v(c, "relative_humidity_min", "humidity_min_pct", "relative_humidity_min_pct", "umidade_min")
        # Em SP, volume de chuva comum permanece no final; risco tem prioridade.
        if mm is not None and mm >= 50:
            add(95, c, f"{n}: até {fmt(mm)} milímetros de chuva {quando}.", f"{fmt(mm)} mm", "chuva", "GRANDE VOLUME DE CHUVA")
        if raj is not None and raj >= 60 and canal != "sp":
            add(90, c, f"{n}: rajadas de até {fmt(raj)} quilômetros por hora {quando}.", f"{fmt(raj)} km/h", "vento", "RAJADAS PREVISTAS")
        if mm is not None and 10 < mm < 50 and canal != "sp":
            add(78, c, f"{n}: previsão de {fmt(mm)} milímetros de chuva {quando}.", f"{fmt(mm)} mm", "chuva", "CHUVA PREVISTA")
        if prob is not None and 70 <= prob <= 100 and canal != "sp":
            add(70, c, f"{n}: {fmt(prob)} por cento de chance de chuva {quando}.", f"{fmt(prob)}%", "chuva", "CHANCE DE CHUVA")
        if um is not None and 0 <= um <= 30 and canal != "sp":
            add(80, c, f"{n}: umidade pode cair a {fmt(um)} por cento {quando}.", f"{fmt(um)}%", "umidade", "UMIDADE MÍNIMA")
        if mx is not None and mx >= 35:
            add(75, c, f"{n}: máxima de {round(mx)} graus {quando}.", f"{round(mx)}°", "calor", "CALOR PREVISTO")
        if mn is not None and mn <= 8:
            add(76, c, f"{n}: mínima de {round(mn)} graus {quando}.", f"{round(mn)}°", "frio", "MÍNIMA PREVISTA")
        if mx is not None and mn is not None and mx - mn >= 12:
            lo, hi = round(mn), round(mx)
            faixas = (
                f"{n}: de {lo} a {hi} graus {quando}.",
                f"{n}, espere {lo} a {hi} graus {quando}.",
                f"Planeje {quando}: {n}, de {lo} a {hi} graus.",
                f"{n}, mínima de {lo} e máxima de {hi} graus {quando}.",
                f"{quando.capitalize()}: {n}, entre {lo} e {hi} graus.",
                f"{n}: {hi} graus de máxima {quando}; mínima de {lo}.",
                f"Vai sair em {n}? {lo} a {hi} graus {quando}.",
                f"{n}, faixa de {lo} a {hi} graus {quando}.",
                f"{n}: {lo} graus de mínima, {hi} de máxima {quando}.",
                f"Antes de sair: {n}, {lo} a {hi} graus {quando}.",
                f"{n}, temperatura prevista {quando}: {lo} a {hi} graus.",
                f"{n}: diferença de {hi-lo} graus entre mínima e máxima {quando}.",
                f"Organize {quando}: {n}, {lo} a {hi} graus.",
                f"Confira {n}: de {lo} a {hi} graus {quando}.",
                f"{n}, máxima de {hi} graus e mínima de {lo} {quando}.",
                f"Para {quando}, {n}: {lo} a {hi} graus.",
                f"{n}: temperatura entre {lo} e {hi} graus {quando}.",
                f"{n}, de {lo} graus até {hi} {quando}.",
                f"Em {n}, {quando}: de {lo} a {hi} graus.",
                f"{n}, previsão de {lo} a {hi} graus {quando}.",
            )
            add(65, c, faixas[slot % len(faixas)], f"{hi}°", "temperatura", "MÁXIMA PREVISTA")
        if mx is not None:
            hi = round(mx)
            frases = (
                f"{n}: máxima de {hi} graus {quando}.",
                f"{n}, prepare-se para {hi} graus {quando}.",
                f"Vai sair em {n}? Máxima de {hi} graus {quando}.",
                f"{n}: até {hi} graus {quando}.",
                f"Planeje {quando}: {n}, máxima de {hi} graus.",
                f"{quando.capitalize()}, {n} pode chegar a {hi} graus.",
                f"{n}, previsão de até {hi} graus {quando}.",
                f"Antes de sair: {n}, {hi} graus de máxima {quando}.",
                f"{n}: a máxima chega a {hi} graus {quando}.",
                f"Quanto faz em {n} {quando}? Até {hi} graus.",
                f"{n}, máxima prevista {quando}: {hi} graus.",
                f"Em {n}, {quando}, máxima de {hi} graus.",
                f"{n}: prepare o dia para até {hi} graus {quando}.",
                f"Confira {n}: {hi} graus de máxima {quando}.",
                f"{n}, o termômetro pode chegar a {hi} graus {quando}.",
                f"{n}: temperatura máxima prevista de {hi} graus {quando}.",
                f"Para {quando}, {n}: máxima de {hi} graus.",
                f"{n}, até {hi} graus na previsão de {quando}.",
                f"{n}: o dia pode chegar a {hi} graus {quando}.",
                f"Organize {quando}: {n}, até {hi} graus.",
            )
            add(40, c, frases[slot % len(frases)], f"{round(mx)}°", "temperatura", "MÁXIMA PREVISTA")
    if not fatos:
        return {"fala": f"Confira a previsão {quando}.", "tema": "tempo", "numero": "", "sub": "", "local": ""}
    melhor = max(f[0] for f in fatos)
    empatados = [f for f in fatos if f[0] == melhor]
    preferidos = [f for f in empatados if f[1]]
    escolhido = (preferidos or empatados)[(slot // 3) % len(preferidos or empatados)][2]
    return escolhido


def gancho_rotativo(locs, data, quando, *, ancora=None, canal=""):
    return gancho_info(locs, data, quando, ancora=ancora, canal=canal)["fala"]


CTA_PREVISAO = "Digite o nome da sua cidade aqui embaixo que eu te envio a previsão atualizada."   # fala final da rede (24/12/2026)


def engajamento_rotativo(data, quando, local="", canal=""):
    """Convite fixo no encerramento de todos os boletins."""
    return CTA_PREVISAO


def escolher_destaque(cidades, data_publicacao=None, personagem="bira"):
    """Alterna a abertura entre os onze municípios, distinguindo manhã e tarde.

    Nos Reels publicados às sextas e aos domingos, Angra dos Reis abre no lugar
    da cidade do rodízio (coletar_tempo.DIAS_ANGRA).

    Mantém as maiores audiências no quadro de cinco cidades, sem duplicações.
    A escolha é determinística por data de publicação e personagem.
    """
    if len(cidades) < 5:
        raise ValueError("São necessárias cinco cidades distintas")
    data_publicacao = data_publicacao or datetime.now(TZ).date()
    por_nome = {c["nome"]: c for c in cidades}
    disponiveis = [nome for nome, _, _ in CIDADES if nome in por_nome]
    if len(disponiveis) != len(CIDADES):
        raise ValueError("Ausência de município regular; publicação bloqueada")

    if personagem not in ("bira", "bia"):
        raise ValueError("Personagem desconhecido")
    deslocamento = 5 if personagem == "bia" else 0
    nome = disponiveis[(data_publicacao.toordinal() + deslocamento) % len(disponiveis)]
    if data_publicacao.weekday() in DIAS_ANGRA and ANGRA_DOS_REIS[0] in por_nome:
        nome = ANGRA_DOS_REIS[0]
    # A cidade principal abre, Valença é fixa e as demais vagas priorizam as maiores audiências.
    escolhidas = [dict(por_nome[nome], vento_kmh=por_nome[nome].get("rajada_kmh"))]
    for candidata in [CIDADE_FIXA_DIARIA, *MAIORES]:
        if len(escolhidas) == 5:
            break
        if candidata in por_nome and candidata != nome:
            c = por_nome[candidata]
            escolhidas.append(dict(c, vento_kmh=c.get("rajada_kmh")))
    if len(escolhidas) < 5:
        for candidata in disponiveis:
            if len(escolhidas) == 5:
                break
            if candidata not in {c["nome"] for c in escolhidas}:
                c = por_nome[candidata]
                escolhidas.append(dict(c, vento_kmh=c.get("rajada_kmh")))
    return escolhidas

def aviso_de_amanha(dia):
    """Aviso do INMET gravado no dia.json pelo passo alerta_amanha. Sem ele ou com erro: boletim normal."""
    dados = dia.get("alerta_amanha") or {}
    if not dados.get("data") or dados["data"] != str(dia["data"])[:10]:
        return None
    try:
        from datetime import timedelta
        import alerta_amanha as am
        # Pico só com a chuva de amanhã (o aviso pode começar hoje).
        ini = datetime.fromisoformat(dados["data"]).replace(tzinfo=TZ)
        locais = [{"name": n, "latitude": la, "longitude": lo} for n, la, lo in CIDADES]
        for a in dados.get("graves") or []:
            recorte = dict(a, inicio=max(datetime.fromisoformat(a["inicio"]), ini).isoformat(),
                           fim=min(datetime.fromisoformat(a["fim"]), ini + timedelta(days=1)).isoformat())
            pico = am.pico_dos_modelos([recorte], datetime.now(TZ), locais)[0].get("pico")
            if pico:
                a["pico"] = pico
    except Exception as exc:
        print("[alerta_amanha] pico não estimado:", repr(exc))
    return {"forecast": {"tomorrow": {"date": dia["data"]}}, "alerta_amanha": dados}


def periodo_predominante(chuvosas):
    """Período com chuva no maior número de cidades; empate: o de maior volume."""
    prep = {"madrugada": "de madrugada", "manhã": "pela manhã", "tarde": "à tarde", "noite": "à noite"}
    votos = {}
    for c in chuvosas:
        for nome in c["chuva_periodo"].lower().split(" / "):
            if nome in prep:
                n, mm = votos.get(nome, (0, 0))
                votos[nome] = (n + 1, mm + ((c.get("periodos") or {}).get(nome) or 0))
    return prep[max(votos, key=votos.get)] if votos else None


def preparar_boletim(dia, personagem, destino):
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    data_publicacao = datetime.now(TZ).date()
    cidades = escolher_destaque(dia["cidades"], data_publicacao, personagem)
    manha = personagem == "bira"
    for cidade in cidades:
        cidade["bairro"] = bairro_do_dia(cidade["nome"], data_publicacao, personagem)
    quando = "hoje" if manha else "amanhã"
    nome = "Bira" if manha else "Bia"
    # Piloto editorial: somente o boletim noturno de 02/12/2026 (previsão de 03/12).
    piloto_rj = not manha and str(dia["data"])[:10] == "2026-12-03" and data_publicacao.isoformat() == "2026-12-02"
    destaque = cidades[0]
    temperatura = round(destaque["max"])
    bairro = destaque.get("bairro")
    # Temperatura municipal no primeiro segundo; bairro apenas como referência.
    info = gancho_info(dia["cidades"], dia["data"], quando, ancora=destaque, canal="sulflu")
    if info["tema"] == "temperatura":
        info = gancho_info([destaque], dia["data"], quando, ancora=destaque, canal="sulflu")
    abertura = info["fala"]
    # Boletim útil (10/12/2026): abre com o fato do dia (calor real e hora da chuva).
    from math import isfinite as _fin
    def _num(v):
        return isinstance(v, (int, float)) and not isinstance(v, bool) and _fin(v)
    chuvosas = [c for c in dia["cidades"] if _num(c.get("chuva_mm")) and c["chuva_mm"] >= 1
                and c.get("chuva_periodo") and c["chuva_periodo"] != "SEM CHUVA SIGNIFICATIVA"]
    periodo = None
    if chuvosas:
        periodo = periodo_predominante(chuvosas)
    t_max = max(round(c["max"]) for c in dia["cidades"])
    sens = dia.get("sensacao_max")
    calor_sens = _num(sens) and sens >= 32 and sens - t_max >= 3
    partes, selos = [], []     # selos: o mesmo fato da fala, escrito na tela de abertura
    if calor_sens:
        partes.append(f"sensação de até {round(sens)} graus")
        selos.append({"texto": f"Sensação de até {round(sens)}°", "palavra": "sensação"})
    elif t_max >= 35:
        partes.append(f"calor forte, com até {t_max} graus")
        selos.append({"texto": f"Calor forte: até {t_max}°", "palavra": "calor"})
    if chuvosas:
        partes.append(f"chuva {periodo}" if periodo else "chance de chuva")
        selos.append({"texto": partes[-1].capitalize(), "palavra": "chuva" if periodo else "chance"})
    if partes:
        abertura = f"{quando.capitalize()} no Sul Fluminense: " + " e ".join(partes) + "."
    comp, media_delta = "", None
    # Regra do canal (10/12/2026): às 18h sempre comparar amanhã com hoje.
    # Com MET o 'hoje' já está incompleto às 18h; aí a temperatura não é comparada.
    if not manha and dia.get("fonte") != "met.no":
        deltas = [c["delta_max"] for c in cidades if _num(c.get("delta_max"))]
        if deltas:
            d = sum(deltas) / len(deltas)
            n = round(abs(d))
            media_delta = d
            graus = "grau" if n == 1 else "graus"
            if d >= 1.5:
                comp = f"Máximas cerca de {n} {graus} acima de hoje."
                selo = f"{n}° mais quente que hoje"
            elif d <= -1.5:
                comp = f"Máximas cerca de {n} {graus} abaixo de hoje."
                selo = f"{n}° menos quente que hoje"
            else:
                comp = "Temperatura parecida com a de hoje."
                selo = "Parecido com hoje"
            selos.append({"texto": selo, "palavra": comp.split()[0]})
            abertura = ((abertura + " ") if abertura else "") + comp
    # Uma fala por cidade mantém mapa e gesto sincronizados.
    falas = []
    # Mesma chuva nas cinco: dita uma vez só, na fala da maior chuva.
    chuvas = {c.get("chuva_fala") or "" for c in cidades}
    chuva_comum = chuvas.pop() if len(chuvas) == 1 else ""
    if not chuva_comum.startswith("Chuva "):
        chuva_comum = ""
    for c in cidades:
        fala = f"{c['nome']}: máxima de {num2words(round(c['max']), lang='pt_BR')} graus"
        delta = c.get('delta_max')
        # Boletim útil: a comparação só entra quando muda o dia (3 graus ou mais).
        # e não quando a abertura já disse praticamente a mesma diferença.
        ja_dito = media_delta is not None and abs(media_delta) >= 1.5 and _num(delta) and abs(delta - media_delta) < 2
        if isinstance(delta, (int,float)) and abs(delta) >= 3 and not ja_dito:
            ref = c.get('comparacao_referencia', 'hoje' if not manha else 'ontem')
            valor = num2words(round(abs(delta)), lang='pt_BR')
            fala += f", {valor} graus a {'mais' if delta > 0 else 'menos'} que {ref}"
        fala += '.'
        if not chuva_comum and c.get('chuva_fala') and not c['chuva_fala'].startswith('Sem chuva'):
            fala += ' ' + c['chuva_fala'] + '.'
        falas.append(fala)
    # Compara TODAS as cidades coletadas, nao apenas as cinco mostradas.
    # Um bairro em foco nao e uma estacao meteorologica: o dado e municipal.
    valores = [(c, float(c.get("chuva_mm") or 0)) for c in dia["cidades"]]
    pico, chuva_max = max(valores, key=lambda v: v[1])
    # Chuva diária >= 50 mm tem prioridade sobre o rodízio de temperatura.
    from math import isfinite
    fortes = sorted((c for c in dia["cidades"] if isinstance(c.get("chuva_mm"), (int, float))
                     and not isinstance(c["chuva_mm"], bool) and isfinite(c["chuva_mm"])
                     and c["chuva_mm"] >= 50), key=lambda c: -c["chuva_mm"])
    if fortes:
        pico = fortes[0]
        chuva_max = pico["chuva_mm"]
        nomes = ", ".join(c["nome"] for c in fortes[:2])
        if len(fortes) > 2:
            nomes += " e outras cidades"
        volume = f"{chuva_max:g}".replace(".", ",")
        abertura = (f"Se você mora em {nomes}, preste atenção! "
                    f"Grande volume de chuva {quando}: até {volume} milímetros em 24 horas.")
        if comp:
            abertura += " " + comp
        # A chuva da cidade citada na abertura não é falada de novo no quadro.
        for i, c in enumerate(cidades):
            if c["nome"] in {f["nome"] for f in fortes[:2]} and c.get("chuva_fala"):
                falas[i] = falas[i].replace(" " + c["chuva_fala"] + ".", "")
    bairro_chuva = bairro_do_dia(pico["nome"], data_publicacao, personagem)
    tem_chuva = chuva_max >= 1.0
    mm = int(round(chuva_max))
    # Hora da chuva da PRÓPRIA cidade do pico, não a da região.
    hora_pico = pico.get("chuva_fala") or ""
    hora_pico = hora_pico.removeprefix("Chuva ") if hora_pico.startswith("Chuva ") else ""
    abre_chuva = f"{chuva_comum} nas cinco cidades. " if chuva_comum else ""
    if fortes:
        frase_chuva = f"{abre_chuva}Maior volume previsto: {volume} milímetros em 24 horas."
        texto_chuva = f"Grande volume previsto em {nomes}: até {volume} mm em 24 horas."
    elif tem_chuva:
        mesma_hora = chuva_comum and hora_pico == chuva_comum.removeprefix("Chuva ")
        frase_chuva = (f"{abre_chuva}Maior volume em {pico['nome']}: {num2words(mm, lang='pt_BR')} "
                       + ("milímetro" if mm == 1 else "milímetros")
                       + (f", {hora_pico}." if hora_pico and not mesma_hora else "."))
        texto_chuva = (f"Maior volume previsto: {pico['nome']}, cerca de {mm} mm"
                       + (f", {hora_pico}." if hora_pico else "."))
    else:
        frase_chuva = "Sem chuva significativa prevista entre as cidades monitoradas."
        texto_chuva = "Sem chuva significativa prevista entre as cidades monitoradas."
    if piloto_rj and not fortes and tem_chuva:
        frase_chuva = (f"Maior chuva em {pico['nome']}: "
                       f"{num2words(mm, lang='pt_BR')} milímetros.")
    # O CTA é fixo, inclusive em dia de chuva intensa.
    chamada = CTA_PREVISAO
    def batida(tipo, fala, **dados):
        return {"tipo": tipo, "fala": fala, "legenda": fala, "dados": dados}
    # Tela de abertura (mapa_visual.tela_numero): o número grande e os fatos da fala.
    tag = f"{quando} no Sul Fluminense"
    if fortes:
        tela = {"cidade": nomes, "numero": f"{volume} mm", "rotulo": "em 24 horas", "bairro": "",
                "tag": tag, "alerta": True,
                "selos": [{"texto": "Grande volume de chuva", "palavra": "Grande"}]
                         + [x for x in selos if "hoje" in x["texto"]]}
    else:
        tela = {"cidade": destaque["nome"], "numero": f"{temperatura}°", "rotulo": "máxima",
                "bairro": bairro or "", "tag": tag, "alerta": False, "selos": selos}
    tela_chuva = None
    if tem_chuva:
        hora = chuva_comum.removeprefix("Chuva ") if chuva_comum else hora_pico
        tela_chuva = {"tag": "Maior volume de chuva", "cidade": pico["nome"], "rotulo": "em 24 horas" if fortes else quando,
                      "numero": f"{volume if fortes else mm} mm",
                      "selos": [{"texto": f"{hora[0].upper()}{hora[1:]}" + (" nas cinco cidades" if chuva_comum else ""),
                                 "palavra": "Chuva" if chuva_comum else hora.split()[0]}] if hora else []}
    batidas = [
        batida("frase", abertura, tela=tela),
        *[batida("resumo", fala, cidades=cidades, titulo="CHUVA E TEMPERATURA") for fala in falas],
        batida("frase", frase_chuva, **({"tela": tela_chuva} if tela_chuva else {})),
        batida("cta", chamada, chamada="DIGITE SUA CIDADE"),
    ]
    # Na tela o volume vai em algarismos; a voz continua por extenso.
    if tem_chuva and not fortes:
        batidas[-2]["legenda"] = frase_chuva.replace(num2words(mm, lang="pt_BR") + " milímetro", f"{mm} milímetro")
    # Aviso do INMET para amanhã: o Reel das 18h abre com ele.
    aviso = None if manha else aviso_de_amanha(dia)
    com_alerta = False
    if aviso:
        try:
            from alerta_completo import abrir_noite
            # O que sai antes se o vídeo passar de 60 s (limite do Story): a dica e o detalhe de cada
            # cidade (que está no quadro). A abertura fica: é ela que compara amanhã com hoje.
            batidas[-2]["dados"]["ordem_corte"], batidas[0]["dados"]["ordem_corte"] = 1, 5
            for b, c in zip([b for b in batidas if b["tipo"] == "resumo"], cidades):
                b["dados"]["fala_curta"] = f"{c['nome']}: máxima de {num2words(round(c['max']), lang='pt_BR')} graus."
            batidas = abrir_noite(batidas, aviso)
            com_alerta = batidas[0]["tipo"] == "alerta"
        except Exception as exc:
            print("[alerta_amanha] bloco não aplicado:", repr(exc))
    # O alerta que abriu as 18h aconteceu? Diz logo depois do quadro (previsto_confirmado.py).
    registro_previsto, confirmacao, pc = {}, None, None
    try:
        import os
        import sys
        for raiz in (os.environ.get("GITHUB_WORKSPACE"), str(Path(__file__).resolve().parents[1])):
            if raiz and (Path(raiz) / "previsto_confirmado.py").exists() and raiz not in sys.path:
                sys.path.append(raiz)
        import previsto_confirmado as pc
        confirmacao = pc.tentar("manha" if manha else "noite")
        batidas = pc.inserir(batidas, confirmacao)
        registro_previsto = pc.no_registro({}, batidas, aviso, confirmacao)
    except Exception as exc:
        print("[previsto] sem confirmação:", repr(exc))
    bloco = {"date": dia["data"], "locations": [
        {"max_c": c["max"], "rain_mm": c.get("chuva_mm", 0)} for c in cidades
    ]}
    data = datetime.fromisoformat(dia["data"]).strftime("%d/%m")
    titulo_legenda = f"Previsão do tempo no Sul Fluminense {quando} ({data})"
    legenda = [
        (f"{titulo_legenda}: atenção em {nomes}, com até {volume} mm de chuva em 24h."
         if fortes else f"{titulo_legenda}: {abertura}"),
        "",
    ]
    legenda.extend(
        f"{c['nome']} — {c['bairro']}: {round(c['min'])}° a {round(c['max'])}°"
        if c.get("bairro") else f"{c['nome']}: {round(c['min'])}° a {round(c['max'])}°"
        for c in cidades
    )
    for c in cidades:
        detalhes = []
        # Boletim útil: só o que foge do padrão (chuva prevista, mudança de 3° ou mais).
        if c.get('chuva_periodo') and c['chuva_periodo'] != 'SEM CHUVA SIGNIFICATIVA':
            detalhes.append('chuva: ' + c['chuva_periodo'].lower())
        if isinstance(c.get('delta_max'), (int, float)) and abs(c['delta_max']) >= 3:
            detalhes.append('máxima ' + format(c['delta_max'], '+g').replace('.', ',') + '° vs. ' + c.get('comparacao_referencia','hoje'))
        if detalhes:
            legenda.append(c['nome'] + ' — ' + '; '.join(detalhes))
    legenda.extend(["", "☔ " + texto_chuva])
    if calor_sens:
        legenda.append(f"🌡️ Sensação de até {round(sens)}°")
    fonte_txt = {"open-meteo": "Open-Meteo", "met.no": "MET Norway (met.no), CC BY 4.0"}.get(dia.get("fonte"))
    legenda += ["", chamada + " 👇"]
    if fonte_txt:
        legenda += ["", "📊 Dados: " + fonte_txt + ". Não substitui alertas da Defesa Civil."]
    legenda += ["", "Siga @previsaosulflu para acompanhar a previsão atualizada."]
    if piloto_rj and not fortes:
        mais_fria = min(cidades, key=lambda c: c["max"])
        mais_quente = max(cidades, key=lambda c: c["max"])
        baixa, alta = round(mais_fria["max"]), round(mais_quente["max"])
        faixa = (f"Máxima de {alta}° nas cinco cidades exibidas" if baixa == alta else
                 f"Máximas entre {baixa}° em {mais_fria['nome']} e {alta}° em {mais_quente['nome']}")
        legenda = [titulo_legenda, "", "🌡️ " + faixa,
                   "☔ " + texto_chuva]
        ventos = [c for c in dia["cidades"] if isinstance(c.get("rajada_kmh"), (int, float))
                  and not isinstance(c.get("rajada_kmh"), bool) and isfinite(c["rajada_kmh"])]
        if ventos:
            vento = max(ventos, key=lambda c: c["rajada_kmh"])
            legenda.append(f"💨 Rajadas de até {vento['rajada_kmh']:g} km/h em {vento['nome']}")
        legenda += [""] + [f"📍 {c['nome']}: {round(c['min'])}° / {round(c['max'])}°" for c in cidades]
        legenda += ["", "Amanhã cedo tem atualização. " + chamada]
        fonte = dia.get("fonte")
        if fonte in ("open-meteo", "met.no"):
            legenda += ["", "📊 Fonte dos dados: " + ("Open-Meteo" if fonte == "open-meteo" else "MET Norway (met.no)")]
        legenda += ["", "Siga @previsaosulflu para acompanhar a previsão atualizada."]
    texto_legenda = "\n".join(legenda) + "\n"
    try:   # bloco do aviso no topo (só às 18h) e legenda sem emojis
        from alerta_completo import legenda_noite
        texto_legenda = legenda_noite(texto_legenda, aviso).rstrip() + "\n"
    except Exception as exc:
        print("[alerta_amanha] legenda sem o bloco de alerta:", repr(exc))
    if confirmacao:
        texto_legenda = pc.na_legenda(texto_legenda, confirmacao)
    (destino / "LEGENDA.txt").write_text(texto_legenda, encoding="utf-8")
    ficha = {
        "formato": "manha_sulflu_detalhado" if manha else "amanha_sulflu_detalhado",
        "versao_detalhes": 1,
        "gancho": abertura,
        "retencao": {"versao": "gancho_factual_v2", "gancho": abertura,
                     "tema": "chuva" if fortes else info["tema"],
                     "turno": "manha" if manha else "noite", **registro_previsto},
        "alerta_chuva_24h": bool(fortes),
        "abre_com_alerta": com_alerta,
        "localidades_alerta": [c["nome"] for c in fortes],
        "cidade_destaque": destaque["nome"],
        "bairro_destaque": bairro,
        "cidade_maior_chuva": pico["nome"] if tem_chuva else None,
        "bairro_maior_chuva": bairro_chuva if tem_chuva else None,
        "maior_chuva_mm": round(chuva_max, 1),
        "temperatura_destaque": temperatura,
        "dia_previsao": dia["data"],
        "quando": quando,
        "cta": chamada,
        "horario_brt": "06:00" if manha else "18:00",
        "estrategia": ("piloto_rj_noturno_20261202" if piloto_rj and not fortes else
                       "rodizio_11_municipios_valenca_fixa_gancho_numero_cta_fixo"),
    }
    (destino / "REEL.metadata.json").write_text(
        json.dumps(ficha, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"forecast": {"today": bloco, "tomorrow": bloco}}, cidades, batidas
