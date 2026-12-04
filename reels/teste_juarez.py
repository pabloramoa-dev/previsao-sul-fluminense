# -*- coding: utf-8 -*-
"""
teste_juarez.py — o Reel unico das 06h.

Cobre o que nao da pra ver sem renderizar: que o modo do dia sai do
`limiares.py` e nao de uma regra escrita a mao aqui; que os dois modos montam o
roteiro que devem montar com cinco cidades; que a duracao estimada acompanha a faixa do
plano v3; que o CTA alterna por paridade em vez de sortear; e que a cena sabe
desenhar o painel de alerta que o modo alerta manda desenhar.

O que este teste NAO cobre, e nenhum teste cobre: o video. Enquadramento, cor,
lip sync e o desenho do Juarez so se conferem olhando o MP4 — rode o workflow
`juarez.yml` pelo botao "Run workflow" com o "publicar" DESMARCADO e baixe o
artifact. E por isso que o workflow imprime a duracao real medida no MP4: a
`estimar_segundos()` daqui e estimativa, e o numero real e que calibra ela.

Roda sem rede, sem manim e sem render.
"""
import ast
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.dirname(AQUI))

import limiares as L
import gerar_juarez as J
import postar_reel as PR

falhas = []


def checar(nome, obtido, esperado):
    ok = obtido == esperado
    print(("  ok   " if ok else "  FALHA ") + nome + f"  ({obtido!r})")
    if not ok:
        falhas.append(f"{nome}: esperado {esperado!r}, veio {obtido!r}")


def entre(nome, valor, lo, hi):
    ok = lo <= valor <= hi
    print(("  ok   " if ok else "  FALHA ") + nome + f"  ({valor:.1f}s)")
    if not ok:
        falhas.append(f"{nome}: {valor:.1f}s fora de [{lo}, {hi}]")


def aborta(nome, fn):
    try:
        fn()
    except SystemExit as e:
        print(f"  ok   {nome}  ({str(e)[:56]}...)")
        return
    print(f"  FALHA {nome}  (nao abortou)")
    falhas.append(nome)


def c(nome, mn, mx, cond="sol", mm=0.0, rajada=None):
    d = {"nome": nome, "min": mn, "max": mx, "cond": cond, "chuva_mm": mm}
    if rajada is not None:
        d["rajada_kmh"] = rajada
    return d


def dia(cidades, umidade=60, data="2026-09-08"):
    return {"data": data, "cidades": cidades, "umidade_min": umidade,
            "destaque": cidades[0]["nome"]}


# Amostra de seis cidades do perfil, suficiente para selecionar cinco no resumo
def regiao(**mudancas):
    base = [c("Volta Redonda", 17, 27), c("Barra Mansa", 17, 28),
            c("Resende", 16, 26), c("Porto Real", 17, 27),
            c("Itatiaia", 15, 25), c("Quatis", 16, 27)]
    for nome, novo in mudancas.items():
        for i, x in enumerate(base):
            if x["nome"].replace(" ", "_").lower() == nome:
                base[i] = novo
    return base


COMUM = dia(regiao())

print("o modo NAO se decide aqui — sai do limiares.py:")
checar("dia comum e rotina", L.modo_do_dia(COMUM), "rotina")
b = J.montar_roteiro(COMUM)
checar("o roteiro concorda com o limiar", b[0]["dados"].get("modo"), "rotina")
checar("e nao abre com o cartaz de alerta", b[0]["tipo"], "gancho")

print("modo ROTINA — as cinco batidas, nesta ordem:")
checar("sequencia", [x["tipo"] for x in b],
       ["gancho", "nenhum", "resumo", "sem_chuva", "cta"])
checar("o resumo le exatamente CINCO cidades",
       len(b[2]["dados"]["cidades"]), 5)
checar("sem cidade repetida no resumo",
       len({c["nome"] for c in b[2]["dados"]["cidades"]}), 5)
checar("as cinco tem minima e maxima",
       all("min" in c and "max" in c for c in b[2]["dados"]["cidades"]), True)
checar("a cidade da vez abre o resumo",
       b[2]["dados"]["cidades"][0]["nome"], "Volta Redonda")
entre("duracao estimada", J.estimar_segundos(b), J.DUR_MIN - 2, J.DUR_MAX)

print("modo ALERTA — abre pelo cartaz, fecha com instrucao:")
ALERTA = dia(regiao(resende=c("Resende", 17, 24, "chuva", 27.0)), data="2026-09-09")
checar("o limiar diz alerta", L.modo_do_dia(ALERTA), "alerta")
ba = J.montar_roteiro(ALERTA)
checar("sequencia", [x["tipo"] for x in ba],
       ["alerta", "gancho", "resumo", "nenhum", "cta", "cta"])
checar("o cartaz traz o tipo certo", ba[0]["dados"]["titulo"], "ALERTA DE CHUVA")
checar("o detalhe traz o numero", ba[0]["dados"]["detalhe"], "chuva de 27mm")
checar("o numero grande na tela", ba[1]["dados"]["numero"], "27mm")
checar("a cidade do pico vai no subtitulo", ba[1]["dados"]["sub"], "RESENDE")
checar("a instrucao e a de chuva", ba[3]["fala"], J.INSTRUCAO["chuva"])
checar("alerta tambem mostra cinco cidades", len(ba[2]["dados"]["cidades"]), 5)
entre("duracao estimada", J.estimar_segundos(ba), J.DUR_MIN - 2, J.DUR_MAX)

print("os cinco tipos de alerta produzem cartaz, numero e instrucao:")
CASOS = [
    ("chuva", dia(regiao(resende=c("Resende", 17, 24, "chuva", 27.0)))),
    ("rajada", dia(regiao(quatis=c("Quatis", 16, 27, rajada=63)))),
    ("calor", dia(regiao(resende=c("Resende", 22, 38)))),
    ("frio", dia(regiao(itatiaia=c("Itatiaia", 6, 18)))),
    ("umidade", dia(regiao(), umidade=17)),
]
for chave, d in CASOS:
    checar(f"{chave}: o limiares devolve a chave", L.alerta_do_dia(d)[0], chave)
    bb = J.montar_roteiro(d)
    checar(f"{chave}: cartaz", bb[0]["dados"]["titulo"], J.CARTAZ[chave])
    checar(f"{chave}: tem instrucao propria",
           bb[3]["fala"].startswith(J.INSTRUCAO[chave][:12].capitalize()[:8]), True)
    entre(f"{chave}: duracao", J.estimar_segundos(bb), J.DUR_MIN - 2, J.DUR_MAX)

print("Pedido de bairro removido em todos os dias:")
for n in range(1, 32):
    bb = J.montar_roteiro(dia(regiao(), data=f"2026-10-{n:02d}"))
    checar(f"dia {n}: sem pedido de bairro", any("bairro" in x["fala"].lower() for x in bb), False)
    checar(f"dia {n}: salvar somente nos dias ímpares",
           sum(x["dados"].get("chamada") == "SALVA PRA CONFERIR" for x in bb), n % 2)

print("o FECHO fixo — a ultima fala de todo Reel, nos dois modos:")
# O CTA de cima alterna porque e a variavel medida; este NAO alterna porque e o
# contrario de uma variavel. Se um dia ele sumir de um dos modos, ou mudar com a
# paridade, ou deixar de ser o ultimo, o habito que ele constroi some junto — e
# isso nao aparece em lugar nenhum, so no numero de seguidores tres semanas
# depois. Por isso esta travado aqui.
FRASE = "Digite aqui o nome da sua cidade que eu te falo a previsão atualizada."
checar("a frase e exatamente a pedida", J.FECHO_CANAL[0], FRASE)
for nome, bb in [("rotina", b), ("alerta", ba)]:
    checar(f"{nome}: a ultima fala e o fecho", bb[-1]["fala"], FRASE)
    checar(f"{nome}: com o cartaz de comentário", bb[-1]["dados"]["chamada"], "COMENTE SUA CIDADE")
# nos 14 dias do experimento, nos dois modos, sem excecao
todos = []
for n in range(8, 22):
    d_rot = dia(regiao(), data=f"2026-09-{n:02d}")
    d_ale = dia(regiao(resende=c("Resende", 17, 24, "chuva", 27.0)), data=f"2026-09-{n:02d}")
    todos += [J.montar_roteiro(d_rot)[-1]["fala"], J.montar_roteiro(d_ale)[-1]["fala"]]
checar("28 roteiros (14 dias x 2 modos) terminam igual", set(todos), {FRASE})
checar("e o fecho nao entra no sorteio da paridade",
       len({J.montar_roteiro(dia(regiao(), data=f"2026-09-{n:02d}"))[-1]["dados"]["chamada"]
            for n in range(8, 22)}), 1)

print("a duracao continua na faixa com a batida a mais:")
# A conta desceu pra 2,82 palavras/s depois do primeiro render real (19,2s
# medidos contra 18,6s estimados). Estes sao os cenarios que mais gastam.
PESADOS = [
    ("rotina impar", dia(regiao(), data="2026-09-09")),
    ("alerta chuva", dia(regiao(resende=c("Resende", 17, 24, "chuva", 27.0)))),
    ("alerta calor", dia(regiao(resende=c("Resende", 22, 38)))),
    ("cidade de nome comprido", dia([c("Barra do Piraí", 16, 27)] + regiao()[:5])),
]
for nome, d in PESADOS:
    entre(f"duracao: {nome}", J.estimar_segundos(J.montar_roteiro(d)), J.DUR_MIN - 2, J.DUR_MAX)

print("boletim com menos de cinco cidades nao pode ser publicado:")
try:
    J.montar_roteiro(dia(regiao()[:4]))
except ValueError:
    checar("falha fechado com quatro cidades", True, True)
else:
    checar("falha fechado com quatro cidades", False, True)

print("a composicao do HyperFrames mostra as CINCO linhas:")
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "hyperframes"))
from compor import cena_quadro, legenda_html
quadro = cena_quadro({"dur": 30, "ceu": "sol"},
                     {"id": "c1", "batidas": [2]}, b)
checar("cinco cidades aparecem no HTML", quadro.count('class="qd-linha"'), 5)
leg, paginas = legenda_html({
    "batidas": b,
    "palavras": [{"b": 2, "s": 3.0, "e": 3.5, "w": "Volta"}],
})
checar("karaoke nao cobre o quadro de cidades", len(paginas), 0)

print("as travas do roteiro valem aqui tambem:")
# 12mm sem codigo de chuva: o gancho prometeria chuva que a batida final nega
neve = dia(regiao(resende=c("Resende", 16, 26, "nublado", 12.0)))
aborta("gancho incoerente aborta antes de renderizar",
       lambda: J.montar_roteiro(neve))

print("a legenda do Juarez existe e passa nas travas do postar_reel:")
checar("tem gancho proprio pros cinco tempos",
       sorted(PR.GANCHOS["juarez"]), ["chuva", "frio", "nublado", "sol", "tempestade"])
checar("nao repete nenhuma frase do velho",
       set(PR.GANCHOS["juarez"].values()) & set(PR.GANCHOS["ranzinza"].values()), set())
cap = PR.legenda(ALERTA, voz="juarez", quando="hoje")
PR.validar_legenda(cap)
PR.validar_coerencia(ALERTA, cap)
checar("a legenda do dia de chuva passa nas duas travas", True, True)
cap2 = PR.legenda(COMUM, voz="juarez", quando="hoje")
PR.validar_legenda(cap2)
PR.validar_coerencia(COMUM, cap2)
checar("a do dia comum tambem", True, True)

print("a cena sabe desenhar o que o roteiro manda:")
# piloto.py importa manim, que nao existe no runner dos testes: le pelo AST.
fonte = ast.parse(open(os.path.join(AQUI, "piloto.py"), encoding="utf-8").read())
texto = open(os.path.join(AQUI, "piloto.py"), encoding="utf-8").read()
tipos = {n.value for n in ast.walk(fonte)
         if isinstance(n, ast.Constant) and isinstance(n.value, str)}
for tipo in {b["tipo"] for b in J.montar_roteiro(COMUM)} | {b["tipo"] for b in ba}:
    if tipo == "nenhum":
        continue
    checar(f"o painel() conhece o tipo {tipo!r}", f'tipo == "{tipo}"' in texto, True)
checar("o piloto importa o juarez_lib", "import juarez_lib as J" in texto, True)
checar("e sabe que o Juarez e um personagem",
       'PERSONAGEM == "juarez"' in texto, True)
checar("'alerta' esta entre as constantes do piloto", "alerta" in tipos, True)

print("o juarez_lib traz o que a cena pede:")
jl = ast.parse(open(os.path.join(AQUI, "juarez_lib.py"), encoding="utf-8").read())
defs = {n.name for n in jl.body if isinstance(n, ast.FunctionDef)}
for nome in ("juarez", "estudio_juarez", "painel_alerta"):
    checar(f"{nome}() existe", nome in defs, True)
# a versao da skill carregava dois sys.path.insert absolutos que so existiam na
# maquina de desenvolvimento; procurar a STRING nao serve, porque o docstring
# conta essa historia de proposito — o que nao pode e sobrar codigo com ela
caminhos = [n.value for n in ast.walk(jl)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and n.value.startswith("/")]
checar("nenhum caminho absoluto no codigo", caminhos, [])

print("o CONTRATO da cena — o que quebraria so na hora de renderizar:")
# Um render custa ~10 minutos de runner. Um AttributeError no minuto 9 (um
# `v["chapeu"]` que o personagem nao devolve, um `J.painel_x` que nao existe)
# custa os 10 minutos inteiros e um dia sem post. Nada disso precisa de manim
# pra ser pego: e tudo nome, e nome se le no AST.


def definidos(arq):
    a = ast.parse(open(os.path.join(AQUI, arq), encoding="utf-8").read())
    nomes = {n.name for n in a.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    nomes |= {t.id for n in a.body if isinstance(n, ast.Assign)
              for t in n.targets if isinstance(t, ast.Name)}
    return nomes


def atributos_de(arq, modulo):
    """Tudo que `arq` le de `modulo.` (ex.: todo J.x dentro do piloto.py)."""
    a = ast.parse(open(os.path.join(AQUI, arq), encoding="utf-8").read())
    return {n.attr for n in ast.walk(a) if isinstance(n, ast.Attribute)
            and isinstance(n.value, ast.Name) and n.value.id == modulo}


def chaves_do_dict(arq, funcao):
    """As chaves do dict(...) que `funcao` devolve."""
    a = ast.parse(open(os.path.join(AQUI, arq), encoding="utf-8").read())
    for n in ast.walk(a):
        if isinstance(n, ast.FunctionDef) and n.name == funcao:
            for r in ast.walk(n):
                if (isinstance(r, ast.Return) and isinstance(r.value, ast.Call)
                        and getattr(r.value.func, "id", "") == "dict"):
                    return {k.arg for k in r.value.keywords}
    return set()


checar("o juarez_lib so pede do dvh_lib o que existe la",
       sorted(atributos_de("juarez_lib.py", "L") - definidos("dvh_lib.py")), [])
checar("o piloto so pede do juarez_lib o que existe la",
       sorted(atributos_de("piloto.py", "J") - definidos("juarez_lib.py")), [])
checar("e do previsao_lib idem",
       sorted(atributos_de("piloto.py", "P") - definidos("previsao_lib.py")), [])

# o dict do personagem: o piloto le v["grupo"], v["boca"] e v["bengala"] — este
# ultimo protegido por `if "bengala" not in v`, que e como o Juarez e a Dona
# Maria escapam da batida da bengala do velho
personagem = chaves_do_dict("juarez_lib.py", "juarez")
for chave in ("grupo", "boca"):
    checar(f"juarez() devolve {chave!r}", chave in personagem, True)
checar("e o piloto protege o que ele nao tem",
       'if "bengala" not in v' in open(os.path.join(AQUI, "piloto.py"),
                                       encoding="utf-8").read(), True)
checar("estudio_juarez() devolve o piso onde o personagem pisa",
       "piso_y" in chaves_do_dict("juarez_lib.py", "estudio_juarez"), True)

print("Dois Reels diarios: 06h e 18h, mais alertas sob demanda:")
# A invariante mais importante deste arquivo, e a que nenhum outro teste pega.
# Nao usa PyYAML de proposito: o job dos testes roda sem `pip install` (fecha em
# menos de 30s por causa disso), entao a leitura e por texto mesmo. Basta: um
# cron comentado tem "#" antes do traco, e e exatamente essa a diferenca que
# importa aqui.
WF = os.path.join(os.path.dirname(AQUI), ".github", "workflows")


def crons_ativos(arquivo):
    linhas = open(os.path.join(WF, arquivo), encoding="utf-8").read().splitlines()
    return [l.strip() for l in linhas
            if l.strip().startswith("- cron:")]


# Um agendamento por turno era suficiente ate os atrasos de 10/11/2026; com
# ficou comentado entre a mesclagem e a conferencia do primeiro MP4. Agora que
# o perfil publica de verdade, zero cron e tao errado quanto dois: significa um
# dia sem post, e um dia sem post nao aparece em lugar nenhum — nao quebra, nao
# manda e-mail, so nao acontece. E este teste que percebe.
checar("o juarez.yml tem tres crons redundantes de manha",
       crons_ativos("juarez.yml"), ['- cron: "0 9 * * *"', '- cron: "19 9 * * *"', '- cron: "42 9 * * *"'])
checar("Ranzinza foi arquivado", os.path.exists(os.path.join(os.path.dirname(WF), "..", "arquivo", "workflows", "ranzinza.yml")), True)
checar("o monitor de alertas inclui diariamente 11h BRT, sem retirar os outros horários",
       any('14' in c.split("'")[1].split()[1].split(',') for c in crons_ativos("monitor_alertas.yml")), True)
# quem publica Reel no perfil do experimento
publicam_reel = sorted(f for f in os.listdir(WF)
                       if f.endswith(".yml")
                       and "postar_reel.py" in open(os.path.join(WF, f),
                                                    encoding="utf-8").read()
                       and crons_ativos(f))
checar("Bira e Bia têm um turno cada", sorted(f for f in os.listdir(WF) if f.endswith(".yml") and crons_ativos(f) and "uses: ./.github/workflows/boletim-regional.yml" in open(os.path.join(WF, f), encoding="utf-8").read()), ["card_amanha.yml", "juarez.yml"])

print("voz do Juarez = voz do Bira (@previsaorj), desde 23/09/2026:")
checar("voz", J.VOZ_BIRA, "pm_alex")
checar("velocidade", J.SPEED_BIRA, 1.04)
checar("gap", J.GAP_ENTRE_BATIDAS, 0.22)
checar("cadeia de audio do Bira",
       J.FILTRO_BIRA, "highpass=f=80,acompressor=threshold=-18dB:ratio=2:"
                      "attack=8:release=180,volume=1.1")
checar("telao chove quando a narracao fala de chuva",
       J.cenario_telao(ALERTA), "chuva")
checar("e fica no ceu da cidade da vez em dia seco", J.cenario_telao(COMUM), "sol")

print("card das 18h (amanha), post de imagem:")
import gerar_card_amanha as CA
cap_c = CA.legenda(CA.DEMO)
cap_j = PR.legenda(CA.DEMO, voz="juarez")
nomes_visiveis = [c["nome"] for c in CA.cidades_do_card(CA.DEMO)]
checar("o card mostra exatamente cinco cidades distintas", len(set(nomes_visiveis)), 5)
checar("a legenda do card mostra exatamente cinco linhas de temperatura",
       sum("° / " in linha for linha in cap_c.splitlines()), 5)
checar("a legenda do Reel mostra exatamente cinco linhas de temperatura",
       sum("° / " in linha for linha in cap_j.splitlines()), 5)
for nome in nomes_visiveis:
    checar(f"{nome} presente na legenda do Reel", f"{nome}: " in cap_j, True)
    checar(f"{nome} presente na legenda do card", f"{nome}: " in cap_c, True)
checar("sexta cidade fora dos dois resumos", "Porto Real: " in cap_j or "Porto Real: " in cap_c, False)
checar("a legenda diz amanha", "amanhã" in cap_c.casefold(), True)
checar("a linha da chuva usa virgula", "6,4 mm" in cap_c, True)
checar("dia seco nao inventa chuva",
       CA.linha_chuva(COMUM["cidades"]), "Amanhã: sem chuva prevista.")
checar("o card.yml tem tres crons redundantes da tarde",
       crons_ativos("card_amanha.yml"), ['- cron: "0 21 * * *"', '- cron: "19 21 * * *"', '- cron: "42 21 * * *"'])
checar("e nao publica Reel",
       "postar_reel.py" in open(os.path.join(WF, "card_amanha.yml"), encoding="utf-8").read(),
       False)

print("coleta Open-Meteo: retries sem usar rede real:")
import io
import json
import urllib.error
from unittest.mock import patch
import coletar_tempo as CT

cidades_teste = [("Volta Redonda", -22.5231, -44.1041),
                 ("Resende", -22.4686, -44.4468)]
amostra_api = [{"daily": {"time": ["2026-11-04"]}} for _ in cidades_teste]
payload = json.dumps(amostra_api).encode("utf-8")
with patch.object(CT.urllib.request, "urlopen",
                  side_effect=[urllib.error.URLError("rede temporariamente indisponivel"),
                               io.BytesIO(payload)]) as rede:
    with patch.object(CT.time, "sleep", return_value=None):
        resultado = CT.buscar(cidades_teste)
    checar("a coleta se recupera após falha temporária", len(resultado), 2)
    checar("consulta novamente após erro", rede.call_count, 2)

payload_parcial = json.dumps(amostra_api[:1]).encode("utf-8")
with patch.object(CT.urllib.request, "urlopen",
                  side_effect=[io.BytesIO(payload_parcial) for _ in range(3)]) as rede:
    with patch.object(CT.time, "sleep", return_value=None):
        try:
            CT.buscar(cidades_teste)
        except RuntimeError:
            checar("resposta parcial bloqueia a coleta", True, True)
        else:
            checar("resposta parcial bloqueia a coleta", False, True)
    checar("resposta parcial repetida até limite de tentativas", rede.call_count, 3)

try:
    CA.cidades_do_card({"cidades": CA.DEMO["cidades"][:4]})
except ValueError:
    checar("card bloqueia previsão com menos de cinco cidades", True, True)
else:
    checar("card bloqueia previsão com menos de cinco cidades", False, True)

print()
if falhas:
    print("FALHOU:")
    for f in falhas:
        print("  -", f)
    raise SystemExit(1)
print("todos os testes passaram")
