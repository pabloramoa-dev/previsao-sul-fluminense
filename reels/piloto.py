"""
piloto.py — Reel diário do @previsaosulflu com o Seu Ranzinza.

9:16 (1080x1920), no tempo EXATO da narração, sem slow-fit (lição #14: cena com
boca sincronizada não pode ser desacelerada).

ORIENTADO A DADOS: nada do dia de hoje está escrito aqui. A cena lê
    {TRAB}/segs.json      -> quando cada fala começa e termina (vem do Kokoro)
    {TRAB}/conteudo.json  -> batidas (tipo de painel, ação do personagem) e cenário

AS QUATRO TÉCNICAS DE RETENÇÃO:
  1. GANCHO — abre com o número mais extremo do dia estalando na tela, não com
     o velho parado dando bom-dia (a decisão de deslizar é tomada em ~1,5s).
  2. LOOP — o primeiro e o último frame são a mesma imagem limpa (sem painel,
     sem legenda), então o replay não tem emenda. Replay é sinal forte.
  3. LEGENDA KARAOKÊ no terço central, palavra por palavra — 65% assiste sem
     som, e o rodapé fica coberto pela interface do Instagram.
  4. CÂMERA — push-in nos primeiros segundos e deriva lenta depois; nunca
     totalmente parada.

E uma quinta coisa, que não é retenção e sim IDENTIFICAÇÃO: o SELO DA CIDADE da
vez, na faixa do painel, durante as primeiras batidas. Ele existe pela grade do
perfil — sem ele, dez Reels seguidos são dez miniaturas idênticas e ninguém
sabe de que cidade é cada uma. Ver `previsao_lib.selo_cidade`.

Render:
  RANZINZA_TRAB=_trab DVH_LIP_JSON=_trab/lip_full.json \
      manim -qm --fps 30 piloto.py Piloto
"""
from manim import *
import numpy as np
import sys, os, json

AQUI = os.path.dirname(os.path.abspath(__file__))
TRAB = os.environ.get("RANZINZA_TRAB", AQUI)
sys.path.insert(0, AQUI)
# dvh_lib.py e dvh_lip.py agora moram nesta mesma pasta (AQUI ja cobre os dois).
# Antes havia aqui um caminho absoluto para /mnt/skills/..., que não existe fora
# da máquina de desenvolvimento.

import previsao_lib as P
import juarez_lib as J
import dvh_lib as L
import dvh_lip as LIP
import vox_papel as VX
import direcao_previsao as DIRECAO
import atuacao_manim as ATUACAO

config.frame_width = 8.0
config.frame_height = 14.222
config.pixel_width = 1080
config.pixel_height = 1920

SEGS = json.load(open(os.path.join(TRAB, "segs.json")))
CONT = json.load(open(os.path.join(TRAB, "conteudo.json")))
BATIDAS = CONT["batidas"]
CENARIO = CONT.get("cenario", "sol")
PERSONAGEM = CONT.get("personagem", "ranzinza")
CENARIO_TIPO = CONT.get("cenario_tipo", "varanda")
CALOR = CONT.get("calor", False)
# O Juarez fala de dentro do estúdio improvisado dele — interior, sem varanda e
# sem tempo caindo em cima. Tudo que é adereço de rua (guarda-chuva, cachecol,
# copo) e toda a animação de céu ficam de fora quando é ele que está no ar.
EH_JUAREZ = PERSONAGEM == "juarez"
# só o Ranzinza abre guarda-chuva: ele fala do tempo que está caindo hoje.
COM_GUARDA_CHUVA = PERSONAGEM not in ("maria", "juarez")
FIM = SEGS[-1]["fim"]
# Estilo colagem de papel (Vox) é o padrão desde 16/09/2026.
# PREVISAO_ESTILO=classico volta ao visual anterior sem editar arquivo.
VOX = VX.ativo()
# Janela da "foto colada": o cenário aparece por ela. De -5.75 (mostra um
# pedaço do chão) a 4.85 (acima do mapa do tempo colado na parede do estúdio).
# O selo e os cartões ficam por cima da foto, como recortes colados.
JANELA_W, JANELA_H, JANELA_Y = 6.9, 10.6, -0.45

Y_PAINEL = 4.5
# O selo da cidade fica ABAIXO da faixa do painel, e não é capricho estético:
# ele é o único elemento desenhado pra ser lido na GRADE do perfil, e a grade
# mostra o Reel recortado (hoje 3:4, |y| <= 5.33; já foi 1:1, |y| <= 4.0). Em
# 3.95 o selo cabe com folga nos dois recortes, o que faz dele o único elemento
# à prova de a Meta mexer nisso de novo.
#
# Embaixo ele também está livre: o topo do Ranzinza é 2.37, o do cartaz do
# gancho (que fica no centro) é 2.91, e a base do selo aqui é 3.33.
Y_SELO = 3.95
# O quadro das cinco cidades não mora na faixa dos outros painéis: durante essa
# batida o personagem SAI do quadro (ver P.sair_de_cena), e o que sobra na tela
# é só a lista. Por isso ele fica no meio da tela, não espremido no topo — não
# há mais cabeça nenhuma pra desviar. Em 1.2, com até 5.6 de altura, ocupa de
# -1.6 a 4.0: bem dentro do enquadramento fechado (|y| <= 5.83).
Y_RESUMO = 1.2
# Visual v2 do Juarez (23/09/2026): cabeça embaixo, cartões em cima.
ESCALA_J = 1.25
Y_CABECA_J = -0.95        # centro da cabeça dele
Y_CENTRO_J = 2.15         # centro dos cartões grandes (gancho, resumo, CTA)
ALTURA_MAX_J = 3.0        # 2.15 ± 1.5: de 0.65 a 3.65, acima do rosto
Y_SELO_J = 4.70           # selo da cidade: acima dos cartões
Y_TARJA_J = -4.42         # AO VIVO · PLANTÃO SUL FLU · hora, na bancada
Y_LEGENDA = -2.2          # terço central, não o rodapé
TETO_CENA = 3.25          # nada do personagem passa disto: acima é o painel
LIMPO = 0.30              # frame limpo no FIM, pro loop fechar
ABERTURA = 0.18           # frame limpo no INÍCIO, pelo mesmo motivo:
                          # se o gancho já estiver na tela no frame 0, o replay
                          # emenda um frame com número num frame sem número.


def janelas(acao):
    """Segundos em que uma ação do personagem deve acontecer."""
    return [(SEGS[i]["ini"], SEGS[i]["fim"])
            for i, b in enumerate(BATIDAS)
            if i < len(SEGS) and (b.get("dados") or {}).get("acao") == acao]


# =====================================================================
#  PAINÉIS — um construtor por tipo de batida
# =====================================================================
# "alerta" não é uma condição do tempo como as outras: é o que `modo_do_dia()`
# devolve quando algum limiar do limiares.py foi cruzado, e chega aqui pelo
# mesmo campo `cor` do gancho. Vermelho porque é a cor que o perfil já usa pra
# fecho e pro X de "chuva nenhuma" — não é uma paleta nova.
CORES_GANCHO = {"frio": "#7ec8f0", "calor": "#ff8a3d", "chuva": "#5aa9e6",
                "seco": P.AMAR, "normal": P.AMAR, "alerta": P.VERM}


def _duplo(a, b):
    return VGroup(a.scale(0.86), b.scale(0.86)).arrange(DOWN, buff=0.25)


def _nuvem_grande():
    n = VGroup(*[Circle(radius=r, fill_color="#cfd8e0", fill_opacity=1,
                        stroke_color=BLACK, stroke_width=5) for r in [0.42, 0.6, 0.48]])
    n[0].shift(LEFT * 0.6)
    n[2].shift(RIGHT * 0.6)
    return n


def _faixa(texto, sub=None, cor=P.AMAR, cor_txt=BLACK, largura=None):
    largura = P.LARG_SEGURA if largura is None else largura
    largura = P.SEGURA if largura is None else largura
    largura = largura if largura is not None else P.larg_segura()
    itens = [Text(texto, font=P.FONTE, weight=BOLD, font_size=44, color=cor_txt)]
    if sub:
        itens.append(Text(sub, font=P.FONTE, weight=BOLD, font_size=30, color="#4a3b00"))
    miolo = VGroup(*itens).arrange(DOWN, buff=0.10)
    if miolo.width > largura - 0.6:
        miolo.scale((largura - 0.6) / miolo.width)
    band = RoundedRectangle(width=largura, height=miolo.height + 0.55, corner_radius=0.2,
                            fill_color=cor, fill_opacity=0.95, stroke_color=BLACK, stroke_width=4)
    miolo.move_to(band)
    return VGroup(band, miolo)


def _card_valor(rotulo, valor):
    """Card com UM número só, no mesmo estilo escuro do card_cidade.

    Existe porque card_cidade() sempre desenha um par "min° / máx°". O painel
    "amplitude" quer mostrar a variação do dia — manhã = mínima, tarde = máxima,
    um número em cada card. Chamando card_cidade(rotulo, x, x) o mesmo valor
    saía impresso duas vezes ("12° / 12°"), que é o que aparece no REEL_V22.mp4.
    """
    largura = P.larg_segura()
    nome = Text(rotulo, font=P.FONTE, weight=BOLD, font_size=42, color=WHITE)
    temp = Text(f"{int(valor)}°", font=P.FONTE, weight=BOLD, font_size=52, color=P.AMAR)
    linha = VGroup(nome, temp).arrange(RIGHT, buff=0.5)
    if linha.width > largura - 0.7:
        linha.scale((largura - 0.7) / linha.width)
    band = RoundedRectangle(width=largura, height=linha.height + 0.55,
                            corner_radius=0.2, fill_color=BLACK, fill_opacity=0.68,
                            stroke_color=WHITE, stroke_width=3)
    linha.move_to(band)
    return VGroup(band, linha)


def painel(tipo, d):
    if tipo == "gancho":
        return P.numero_gigante(d["numero"], d.get("sub"),
                                cor=CORES_GANCHO.get(d.get("cor"), P.AMAR))
    if tipo == "cidade":
        c = d["cidade"]
        return P.card_cidade(c["nome"], c["min"], c["max"], c.get("cond", "sol"))
    if tipo == "resumo":
        # com o personagem fora de cena o quadro fica sozinho: cabe mais folga
        # entre as linhas e um título maior, que é o que se lê de longe
        return P.card_resumo(d["cidades"], d.get("titulo", "AS CINCO PRINCIPAIS"),
                             altura_max=5.6, buff=0.34, fs_titulo=32)
    if tipo == "amplitude":
        c = d["cidade"]
        return _duplo(_card_valor("Manhã", c["min"]),
                      _card_valor("Tarde", c["max"]))
    if tipo == "duas_cidades":
        a, b = d["a"], d["b"]
        return _duplo(P.card_cidade(a["nome"], a["min"], a["max"]),
                      P.card_cidade(b["nome"], b["min"], b["max"]))
    if tipo == "umidade":
        return _faixa(f"UMIDADE {d['umidade']}%", "beba água", largura=P.larg_segura())
    if tipo == "sem_chuva":
        xis = VGroup(
            Line(LEFT * 0.85 + UP * 0.85, RIGHT * 0.85 + DOWN * 0.85, stroke_color=P.VERM, stroke_width=18),
            Line(LEFT * 0.85 + DOWN * 0.85, RIGHT * 0.85 + UP * 0.85, stroke_color=P.VERM, stroke_width=18))
        return VGroup(_nuvem_grande(), xis)
    if tipo == "chuva":
        c = d["cidade"]
        gotas = VGroup(*[Line(ORIGIN, DOWN * 0.32, stroke_color="#5aa9e6", stroke_width=8)
                         .shift(RIGHT * x + DOWN * 0.85) for x in (-0.5, 0.0, 0.5)])
        return VGroup(_nuvem_grande(), gotas,
                      Text(f"{c['chuva_mm']}mm", font=P.FONTE, weight=BOLD,
                           font_size=38, color=WHITE).shift(DOWN * 1.6))
    if tipo == "preparar":
        # o bloco útil da Dona Maria: o que deixar separado HOJE pra amanhã
        return _faixa(d.get("cartaz", "AMANHÃ"), "deixe separado hoje",
                      cor=P.AMAR)
    if tipo == "uv":
        u = d["uv"]
        cor = "#8fbf72" if u <= 5 else ("#e8b04b" if u <= 7 else P.VERM)
        return _faixa(f"UV {u}", d.get("aviso", ""), cor=cor,
                      cor_txt=BLACK if u <= 7 else WHITE)
    if tipo == "sensacao":
        return _duplo(_card_valor("Termômetro", d["real"]),
                      _card_valor("Você sente", d["sente"]))
    if tipo == "alerta":
        # O painel de alerta do Juarez, vindo do juarez_lib: vermelho com
        # triângulo amarelo, e não a faixa comum. É o único painel do repo que
        # `modo_do_dia()` autoriza — nenhum roteiro pode desenhar este cartaz
        # num dia em que nenhum limiar foi cruzado (ver limiares.modo_do_dia).
        return J.painel_alerta(d.get("titulo", "ALERTA"), d.get("detalhe", ""))
    if tipo == "cta":
        return P.cta_seguir(
            chamada=d.get("chamada", "TEU BAIRRO NA DM"),
            sub=d.get("sub", "manda o nome e eu respondo a previsão daí"))
    if tipo == "fecho":
        # o texto vem da batida: o velho fecha chamando o vídeo de amanhã,
        # a Dona Maria fecha porque acabou de DAR a previsão de amanhã
        return _faixa(d.get("texto", "SEGUE PRA PREVISÃO DE AMANHÃ"),
                      cor=P.VERM, cor_txt=WHITE)
    return None


def painel_vox(tipo, d, semente):
    """Mesmo cartão do painel clássico, colado como recorte de papel."""
    if tipo == "cta":
        return VX.cartao_cta(chamada=d.get("chamada", "TEU BAIRRO NA DM"),
                             sub=d.get("sub", "manda o nome e eu respondo a previsão daí"),
                             largura=P.larg_segura() - 0.3)
    m = painel(tipo, d)
    if m is None:
        return None
    g = VX.colar_painel(m, semente=semente)
    if tipo == "alerta":
        c = VX.carimbo("ATENÇÃO", cor="amarelo", tam=34, girar=-0.2, sobre="vermelho")
        c.scale_to_fit_width(min(2.6, g.width * 0.42))
        c.move_to(g.get_corner(DOWN + RIGHT) + LEFT * 0.9 + DOWN * 0.15)
        g.add(c)
    return g


class Piloto(MovingCameraScene):
    def construct(self):
        # ---------------- cenário com movimento ----------------
        if EH_JUAREZ:
            # Interior. Sem sol pra girar, sem nuvem pra deslizar e sem chuva
            # pra cair — `animar_cenario()` leria `cen["nuvens"]`, que o estúdio
            # não tem. O movimento aqui vem do respirar() do personagem e do
            # push-in da câmera, que continuam valendo: nada congela.
            # Visual v2 (23/09/2026): telejornal com telão da paisagem do Sul
            # Fluminense. O céu do telão é o tempo do dia (CENARIO), e o
            # movimento (nuvem, fumaça da usina, chuva, AO VIVO) fecha o loop.
            cen = J.estudio_juarez(CENARIO, hora=CONT.get("hora", "06:00"), rotulo=CONT.get("rotulo_estudio", "PLANTÃO SUL FLU"), vivo=CONT.get("selo_estudio", "AO VIVO"))
            self.add(cen["grupo"])
            J.animar_estudio(cen, FIM)
        elif CENARIO_TIPO == "quintal":
            cen = P.quintal_varal(CENARIO)
            # brisa constante: o varal é cenário, não é mais o assunto dela
            P.roupas_balancando(cen["roupas"], vento=CONT.get("vento_visual", 0.7))
            self.add(cen["grupo"])
            P.animar_cenario(self, cen, CENARIO, calor=CALOR, duracao=FIM)
        else:
            cen = P.varanda(CENARIO)
            self.add(cen["grupo"])
            P.animar_cenario(self, cen, CENARIO, calor=CALOR, duracao=FIM)

        # ---------------- colagem: a folha com a janela por cima do cenário ----
        if VOX:
            folha, retic = VX.janela_colada(JANELA_W, JANELA_H, centro=(0, JANELA_Y),
                                            girar=-0.012, semente=3)
            self.add(folha, *retic)

        # ---------------- personagem ----------------
        if EH_JUAREZ:
            v = J.juarez()
        elif PERSONAGEM == "maria":
            v = P.dona_maria()
        else:
            v = P.ranzinza()
        G = v["grupo"]
        if EH_JUAREZ:
            # Enquadramento VALIDADO na skill: escala 1.55, os pés ancorados no
            # piso do estúdio e um deslocamento de 0.3 pra direita, que abre o
            # lado esquerdo pro mapa do tempo colado na parede. Ancorar (e não
            # fixar um y) é o que faz o personagem pisar no chão mesmo se o
            # cenário mudar de altura.
            # Visual v2: atrás da bancada, do peito pra cima, centralizado.
            # Ancora pelo CENTRO DA CABEÇA (e não pelos pés): é o rosto que
            # não pode ficar embaixo de cartão nenhum. Os cartões moram de
            # Y_CENTRO_J pra cima; a cabeça, abaixo deles.
            G.scale(ESCALA_J)
            G.shift(UP * (Y_CABECA_J - v["cab"].get_center()[1])
                    + RIGHT * (0 - v["cab"].get_center()[0]))
        else:
            G.scale(1.3).move_to([0, -2.4 if PERSONAGEM == "maria" else -1.2, 0])

        # Em dia de chuva o guarda-chuva soma altura ao personagem e o domo
        # invade a faixa do painel de dados. Mede o conjunto ANTES de montar a
        # cena e abaixa o personagem só o necessário.
        # A Dona Maria não usa guarda-chuva desde que passou a falar do dia
        # seguinte: o cenário dela é o entardecer de hoje, não a chuva de amanhã.
        if COM_GUARDA_CHUVA and CENARIO in ("chuva", "tempestade"):
            prova = P.guarda_chuva(v)
            excesso = prova.get_top()[1] - TETO_CENA
            if excesso > 0:
                G.shift(DOWN * excesso)
        if VOX:
            self.add(VX.adesivo_personagem(v), G)
        else:
            self.add(G)
        if EH_JUAREZ:
            # a bancada entra DEPOIS do personagem: fica na frente dele
            self.add(cen["bancada"])
        # período ajustado pra caber um nº inteiro de respiros no vídeo (loop)
        L.respirar(G, amp=0.045, periodo=FIM / max(1, round(FIM / 3.0)))
        if DIRECAO.ativo():
            arquivo = os.path.join(TRAB, 'direcao.json')
            plano = (json.load(open(arquivo, encoding='utf-8')) if os.path.isfile(arquivo)
                     else DIRECAO.planejar(BATIDAS, SEGS, PERSONAGEM))
            # Braço esquerdo livre; os movimentos preexistentes continuam na mão direita.
            ATUACAO.anexar(self, v, G, plano,
                           escala=ESCALA_J if EH_JUAREZ else 1.3)

        v["boca"].set_stroke(opacity=0)
        LIP.anexar_lipsync(self, v["boca"], t0=0.0, escala=1.25, deslocamento=DOWN * 0.04)

        # ---------------- ações e adereços ----------------
        if PERSONAGEM == "maria":
            jw = janelas("apontar")
            if jw:
                P.apontar(v, jw)
        if EH_JUAREZ:
            extras = {}          # nada de cachecol nem guarda-chuva no estúdio
        else:
            extras = P.vestir(self, v, CENARIO,
                              janelas_frio=janelas("tremer") or None,
                              janelas_calor=janelas("abanar") or None,
                              janelas_beber=janelas("beber") or None,
                              com_guarda_chuva=COM_GUARDA_CHUVA)

        self.add((VX.marca() if VOX else P.marca_dagua()).move_to([0, 6.35, 0]))
        if EH_JUAREZ:
            # AO VIVO · PLANTÃO SUL FLU · hora — tarja de telejornal
            self.add(cen["tarja"].move_to([0, Y_TARJA_J, 0]))

        # ---------------- o personagem sai de cena no resumo ---------------
        # Enquanto ele lê as cinco cidades, o quadro delas ocupa o centro da
        # tela e o personagem sai pela direita. Ele volta a tempo de encerrar.
        #
        # Guarda-chuva e cachecol são desenhados UMA vez, na posição do
        # personagem, e não o seguem (o copo, o bafo e o suor seguem, porque
        # esses leem `v["maoE"]`/`v["boca"]` a cada frame). Se só o grupo
        # saísse, os dois ficariam pendurados no ar no meio do céu — por isso
        # eles viajam junto.
        janela_resumo = [(SEGS[i]["ini"], SEGS[i]["fim"])
                         for i, b in enumerate(BATIDAS)
                         if i < len(SEGS) and b["tipo"] == "resumo"]
        if janela_resumo and not EH_JUAREZ:     # o Juarez é o âncora: fica
            r_ini, r_fim = janela_resumo[0]
            juntos = [G] + [extras[k] for k in ("guarda_chuva", "cachecol")
                            if k in extras]
            P.sair_de_cena(G, juntos, r_ini, r_fim)

        # ---------------- TÉCNICA 4: câmera nunca parada ----------------
        # a câmera termina de voltar ANTES do fim e fica parada no enquadramento
        # inicial durante os últimos LIMPO segundos — assim o último frame é
        # mesmo igual ao primeiro, e não "quase"
        P.camera_push_in(self, dur=2.0, duracao=FIM - LIMPO)

        # ---------------- painéis (TÉCNICA 1: gancho estala) --------------
        paineis = []
        for i, b in enumerate(BATIDAS):
            if i >= len(SEGS):
                break
            # TÉCNICA 2: primeiro e último frame IGUAIS (limpos) -> replay sem emenda
            ini = max(SEGS[i]["ini"], ABERTURA)
            fim = SEGS[i]["fim"] if i + 1 < len(BATIDAS) else FIM - LIMPO
            m = (painel_vox(b["tipo"], b.get("dados") or {}, semente=i + 1) if VOX
                 else painel(b["tipo"], b.get("dados") or {}))
            if m is None:
                continue
            if EH_JUAREZ:
                # acima da cabeça dele — nunca em cima do rosto
                if m.height > ALTURA_MAX_J:
                    m.scale_to_fit_height(ALTURA_MAX_J)
                m.move_to([0, Y_CENTRO_J, 0])
            elif b["tipo"] in ("gancho", "cta"):
                m.move_to([0, 1.2, 0])          # centro da tela
            elif b["tipo"] == "resumo":
                m.move_to([0, Y_RESUMO, 0])     # tela inteira: o boneco saiu
            else:
                m.move_to([0, Y_PAINEL, 0])
            paineis.append((ini, fim, m))
        self.add(VX.trilha_colada(paineis) if VOX else P.trilha_temporal(paineis, pop=0.20))

        # ---------------- selo da cidade da vez (o que a GRADE mostra) -----
        # ELE COMEÇA NO FRAME ZERO, e é essa a diferença que importa: o
        # Instagram usa o primeiro frame como capa quando não recebe outra
        # ordem, e é a capa que vira a miniatura da grade. Enquanto o selo só
        # aparecia a partir de ABERTURA, a grade dependia inteiramente do
        # `thumb_offset` do postar_reel.py — se a Meta ignorasse o parâmetro, a
        # miniatura saía sem nome nenhum.
        #
        # Pôr coisa no frame 0 normalmente quebraria o loop (o primeiro e o
        # último frame têm que ser idênticos). Por isso o selo VOLTA nos
        # últimos LIMPO segundos: os dois extremos do vídeo mostram a mesma
        # imagem, agora com o nome da cidade nos dois.
        #
        # No meio ele sai: a faixa é ocupada pela primeira batida que desenha
        # um cartão lá em cima.
        destaque = CONT.get("destaque")
        if destaque:
            fim_selo = FIM - LIMPO
            for i, b in enumerate(BATIDAS):
                if i == 0 or i >= len(SEGS):
                    continue
                if b["tipo"] in ("gancho", "cta"):
                    continue          # esses dois vão pro centro, não pra faixa
                if painel(b["tipo"], b.get("dados") or {}) is not None:
                    fim_selo = max(SEGS[i]["ini"], ABERTURA)
                    break
            base_selo = (VX.selo(destaque, CONT.get("destaque_rotulo", "HOJE EM"),
                                 largura=P.larg_segura() - 0.4) if VOX
                         else P.selo_cidade(destaque, CONT.get("destaque_rotulo", "HOJE EM")))
            base_selo.move_to([0, Y_SELO_J if EH_JUAREZ else Y_SELO, 0])
            # adicionado JÁ montado (e não por trilha_temporal, que só desenha
            # no primeiro tick do updater): assim ele existe no frame 0, que é
            # exatamente o frame que precisa dele
            selo = base_selo.copy()
            self.add(selo)
            st_selo = {"t": 0.0, "on": True}

            def _selo(mo, dt):
                st_selo["t"] += dt
                on = st_selo["t"] < fim_selo or st_selo["t"] >= FIM - LIMPO
                if on != st_selo["on"]:
                    mo.become(base_selo.copy() if on else VGroup())
                    st_selo["on"] = on
            selo.add_updater(_selo)

        # ---------------- TÉCNICA 3: legenda karaokê central --------------
        legs = []
        for i, b in enumerate(BATIDAS):
            if i >= len(SEGS) or b["tipo"] in ("gancho", "cta", "resumo"):
                continue    # no gancho o número JÁ é o texto, e no resumo o
                            # quadro das cinco cidades já é a legenda inteira —
                            # repetir os mesmos números embaixo só rouba atenção
                            # de quem está procurando a linha da cidade dele
            ini = max(SEGS[i]["ini"], ABERTURA)
            fim = SEGS[i]["fim"] if i + 1 < len(BATIDAS) else FIM - LIMPO
            y_leg = J.Y_LEGENDA_BANCADA if EH_JUAREZ else Y_LEGENDA
            if VOX:
                legs += VX.legenda_karaoke_papel(b["legenda"], ini, fim, y=y_leg,
                                                 fs=48, larg=P.SEGURA - 0.6)
            else:
                legs += P.legenda_karaoke(b["legenda"], ini, fim, y=y_leg, fs=48)
        if os.environ.get("PREVISAO_HF_CAPTIONS") != "1":
            self.add(P.trilha_temporal(legs, pop=0.10))

        # ---------------- névoa nas batidas marcadas ----------------
        jn = [(SEGS[i]["ini"], SEGS[i]["fim"]) for i, b in enumerate(BATIDAS)
              if i < len(SEGS) and (b.get("dados") or {}).get("nevoa")]
        if jn and CENARIO != "frio":
            P.nevoa(self, janelas=jn)

        # ---------------- bengala batendo no chão (só o Ranzinza) ----------
        if "bengala" not in v:
            self.wait(FIM)
            return
        beng = v["bengala"]
        stb = {"t": 0.0, "o": 0.0}
        b_ini = SEGS[min(1, len(SEGS) - 1)]["ini"] + 0.4

        def _bengala(mo, dt):
            stb["t"] += dt
            d = stb["t"] - b_ini
            novo = 0.20 * np.sin(d / 0.34 * PI) if 0 <= d < 0.34 else 0.0
            mo.shift(UP * (novo - stb["o"]))
            stb["o"] = novo
        beng.add_updater(_bengala)

        self.wait(FIM)
