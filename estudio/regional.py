"""Boletins regionais de 6h e 18h, com destaque rotativo entre cinco cidades."""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from num2words import num2words
from coletar_tempo import MAIORES, CIDADES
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


def engajamento_rotativo(data, quando, local="", canal=""):
    """Um pedido útil por edição, com rodízio independente do gancho."""
    from datetime import date, timedelta
    try:
        dia = date.fromisoformat(str(data)[:10])
    except (ValueError, TypeError):
        dia = date.today()
    noite = quando == "amanhã"
    # Retenção: um CTA contextual; preserva o pedido de compartilhamento noturno.
    if noite:
        return "Manda pra quem vai sair amanhã."

    pub = dia - timedelta(days=int(noite))
    slot = pub.toordinal() * 2 + int(noite) + sum(ord(ch) for ch in canal)
    familias = (
        ("Envie a previsão a quem vai sair.", "Compartilhe com quem mora na região.", "Manda pra quem precisa dessa previsão.", "Envie para quem vai viajar."),
        ("Qual sua cidade? Comente aqui.", "Como está o tempo aí? Comente.", "De qual bairro você nos acompanha?", "Qual cidade quer ver por aqui?"),
        ("Salve para consultar antes de sair.", "Guarde esta previsão para seu dia.", "Salve o boletim para planejar.", "Salve para conferir mais tarde."),
        ("Siga para acompanhar a previsão diária.", "Siga e acompanhe o tempo na região.", "Acompanhe o perfil para novos boletins.", "Siga para conferir a próxima previsão."),
    )
    if local and slot % len(familias) == 0:
        return (f"Envie a previsão para alguém de {local}.",
                f"Manda pra quem mora em {local} conferir a previsão.",
                f"Compartilhe com quem vai sair em {local}.",
                f"Envie para quem conhece alguém de {local}.")[(slot // len(familias)) % 4]
    return familias[slot % len(familias)][(slot // len(familias)) % 4]


def escolher_destaque(cidades, data_publicacao=None, personagem="bira"):
    """Alterna a abertura entre os dez municípios, distinguindo manhã e tarde.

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
    # A cidade principal abre. As outras quatro priorizam as maiores audiências.
    escolhidas = [dict(por_nome[nome], vento_kmh=por_nome[nome].get("rajada_kmh"))]
    for candidata in MAIORES:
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
    if bairro and info["local"] == destaque["nome"] and not piloto_rj:
        abertura += f" Bairro em foco: {bairro}."
    # Minima e maxima continuam visiveis; fala resumida abre espaco para os bairros.
    outras = [f"{c['nome']}, {num2words(round(c['max']), lang='pt_BR')}"
              for c in cidades if c["nome"] != info["local"] or info["tema"] not in ("temperatura", "calor")]
    previsoes = "; ".join(outras) + " graus."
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
    bairro_chuva = bairro_do_dia(pico["nome"], data_publicacao, personagem)
    tem_chuva = chuva_max >= 1.0
    mm = int(round(chuva_max))
    if fortes:
        frase_chuva = "Evite áreas alagadas e acompanhe a Defesa Civil."
        texto_chuva = f"Grande volume previsto em {nomes}: até {volume} mm em 24 horas."
    elif tem_chuva:
        frase_chuva = (f"Maior chuva prevista em {pico['nome']}: "
                       f"{num2words(mm, lang='pt_BR')} milímetros. "
                       f"Bairro da vez: {bairro_chuva}.")
        texto_chuva = (f"Maior volume municipal previsto: {pico['nome']}, "
                       f"cerca de {mm} mm. Bairro em foco: {bairro_chuva}.")
    else:
        frase_chuva = "Sem chuva significativa prevista entre as cidades monitoradas."
        texto_chuva = frase_chuva
    if piloto_rj and not fortes and tem_chuva:
        frase_chuva = (f"Maior chuva em {pico['nome']}: "
                       f"{num2words(mm, lang='pt_BR')} milímetros.")
    # CTA único, útil e atrelado aos dados reais do boletim.
    if tem_chuva and pico["nome"] == destaque["nome"]:
        chamada = f"Envia pra quem mora em {destaque['nome']} e precisa se preparar pra chuva."
    elif tem_chuva:
        chamada = f"Envia pra quem conhece alguém em {pico['nome']}."
    elif temperatura >= 32:
        chamada = f"Envia pra quem vai sair no calor de {destaque['nome']}."
    elif temperatura <= 17:
        chamada = f"Envia pra quem vai sair cedo em {destaque['nome']}."
    else:
        chamada = f"Envia pra alguém de {destaque['nome']} conferir a previsão."
    chamada = engajamento_rotativo(dia["data"], quando, destaque["nome"], "sulflu")
    if fortes:
        chamada = "Compartilhe com quem mora nessas regiões."
    def batida(tipo, fala, **dados):
        return {"tipo": tipo, "fala": fala, "legenda": fala, "dados": dados}
    batidas = [
        batida("frase", abertura),
        batida("resumo", previsoes, cidades=cidades, titulo="CIDADES E BAIRROS"),
        batida("frase", frase_chuva),
        batida("cta", chamada, chamada="ACOMPANHE A PREVISÃO"),
    ]
    bloco = {"date": dia["data"], "locations": [
        {"max_c": c["max"], "rain_mm": c.get("chuva_mm", 0)} for c in cidades
    ]}
    data = datetime.fromisoformat(dia["data"]).strftime("%d/%m")
    tag = "#" + "".join(destaque["nome"].split())
    legenda = [
        (f"ATENÇÃO: {nomes} — até {volume} mm de chuva em 24h {quando}!" if fortes
         else abertura),
        f"{nome} | Previsão de {quando}, {data}",
        "",
    ]
    legenda.extend(
        f"{c['nome']} — {c['bairro']}: {round(c['min'])}° a {round(c['max'])}°"
        if c.get("bairro") else f"{c['nome']}: {round(c['min'])}° a {round(c['max'])}°"
        for c in cidades
    )
    legenda.extend(["", "☔ " + texto_chuva,
                    "Bairros são referências locais; a chuva é prevista para o município."])
    legenda += ["", chamada, "", "@previsaosulflu #SulFluminense #PrevisãoDoTempo"]
    if piloto_rj and not fortes:
        mais_fria = min(cidades, key=lambda c: c["max"])
        mais_quente = max(cidades, key=lambda c: c["max"])
        baixa, alta = round(mais_fria["max"]), round(mais_quente["max"])
        faixa = (f"Máxima de {alta}° nas cinco cidades exibidas" if baixa == alta else
                 f"Máximas entre {baixa}° em {mais_fria['nome']} e {alta}° em {mais_quente['nome']}")
        legenda = ["Amanhã no Sul Fluminense: o tempo fica assim.", "", "🌡️ " + faixa,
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
        legenda += ["", "@previsaosulflu #PrevisaoSulFlu #TempoAmanha #SulFluminense"]
    (destino / "LEGENDA.txt").write_text("\n".join(legenda) + "\n", encoding="utf-8")
    ficha = {
        "formato": "manha_sulflu_20_25" if manha else "amanha_sulflu_20_25",
        "gancho": abertura,
        "retencao": {"versao": "gancho_factual_v2", "gancho": abertura,
                     "tema": "chuva" if fortes else info["tema"],
                     "turno": "manha" if manha else "noite"},
        "alerta_chuva_24h": bool(fortes),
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
                       "rodizio_10_municipios_gancho_numero_cta_contextual"),
    }
    (destino / "REEL.metadata.json").write_text(
        json.dumps(ficha, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return {"forecast": {"today": bloco, "tomorrow": bloco}}, cidades, batidas
