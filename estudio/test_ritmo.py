"""Roteiro sem repetição, telas com número e volume final (sem rede nem render)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "reels"), str(ROOT / "estudio"), str(ROOT / "tools")]
import finalizar_reel_sulflu as F
import mapa_visual as M
from coletar_tempo import CIDADES
from regional import preparar_boletim


HORARIO = r"(?i)madrugada|manhã\b(?<!amanhã)|tarde|noite|\d ?h\b|\bhoras\b"


def cidade(nome, **extra):
    c = {"nome": nome, "min": 20.2, "max": 31.4, "cond": "chuva", "chuva_mm": 5, "delta_max": -3.6,
         "comparacao_referencia": "hoje"}
    return dict(c, **extra)


def roteiro(cidades, personagem="bia", dia=date(2026, 11, 16)):
    with tempfile.TemporaryDirectory() as tmp, patch("regional.datetime") as tempo:
        tempo.now.return_value.date.return_value = dia
        return preparar_boletim({"data": "2026-11-17", "cidades": cidades, "fonte": "open-meteo"}, personagem, tmp)[2]


class Roteiro(unittest.TestCase):
    def test_nunca_diz_o_periodo_da_chuva(self):
        mistas = [cidade(n) for n, _, _ in CIDADES]
        mistas[0]["chuva_mm"], mistas[5]["chuva_mm"] = 0, 22
        todas = [cidade(n) for n, _, _ in CIDADES]
        for personagem in ("bira", "bia"):
            for cidades in (mistas, todas):
                b = roteiro(cidades, personagem)
                telas = [x["dados"].get("tela") for x in b]
                self.assertNotRegex(" ".join(x["fala"] + x["legenda"] for x in b) + str(telas), HORARIO)
                self.assertIn("previsão de chuva", b[0]["fala"])
                self.assertNotRegex("".join(M.resumo_linha(c) for c in cidades), HORARIO)
        b = roteiro(mistas)
        self.assertIn(f"{mistas[5]['nome']}: vinte e dois milímetros.", b[-2]["fala"])
        self.assertIn("22 milímetros", b[-2]["legenda"])

    def test_informacao_igual_nas_cinco_e_dita_uma_vez(self):
        falas = [x["fala"] for x in roteiro([cidade(n) for n, _, _ in CIDADES])]
        self.assertEqual(sum("Chuva prevista nas cinco cidades" in f for f in falas), 1)
        self.assertEqual(sum("abaixo de hoje" in f for f in falas), 1)
        self.assertFalse(any("a menos que hoje" in f or "Chuva" in f for f in falas[1:6]))

    def test_diferenca_que_foge_da_media_continua_falada(self):
        cidades = [cidade(n) for n, _, _ in CIDADES]
        next(c for c in cidades if c["nome"] == "Valença")["delta_max"] = -7.2
        self.assertTrue(any("Valença" in b["fala"] and "sete graus a menos" in b["fala"] for b in roteiro(cidades)))

    def test_chuva_forte_abre_com_o_volume(self):
        cidades = [cidade(n) for n, _, _ in CIDADES]
        cidades[2]["chuva_mm"] = 64.5
        tela = roteiro(cidades)[0]["dados"]["tela"]
        self.assertEqual((tela["numero"], tela["cidade"], tela["alerta"]), ("64,5 mm", cidades[2]["nome"], True))

    def test_sem_chuva_nao_cria_tela_de_volume(self):
        seco = dict(chuva_mm=0)
        b = roteiro([cidade(n, **seco) for n, _, _ in CIDADES])
        self.assertNotIn("tela", b[-2]["dados"])
        self.assertNotIn("huva", b[0]["fala"])


class Telas(unittest.TestCase):
    def pacote(self):
        cs = [cidade(n) for n in ("Barra Mansa", "Barra do Piraí", "Valença", "Resende", "Quatis")]
        bat = [{"dados": {}, "ini": 0, "fim": 2}, {"dados": {"cidades": cs}, "ini": 2, "fim": 9}]
        q = {"id": "s1-quadro", "batidas": [1], "ini": 2}
        ws = "Barra do Piraí: trinta. Barra Mansa: vinte.".split()
        return {"cenas": [{"id": "s0", "batidas": [0], "ini": 0}, q], "dur": 10, "data": "2026-11-17",
                "palavras": [{"w": w, "s": 2 + i, "b": 1} for i, w in enumerate(ws)]}, q, bat

    def test_so_a_cidade_falada_espera_a_voz(self):
        html = M.cena_mapa(*self.pacote())
        self.assertEqual(html.count("data-espera"), 2)
        self.assertIn('sf-max">31°', html)      # mesmo arredondamento da fala

    def test_primeira_tela_nasce_visivel_e_as_outras_entram(self):
        d = {"tela": {"tag": "Hoje", "cidade": "Quatis", "numero": "36°", "rotulo": "máxima",
                      "selos": [{"texto": "Previsão de chuva", "palavra": "chuva"}]}}
        bat = [{"dados": d, "ini": 0, "fim": 4}]
        cena = {"id": "s0", "batidas": [0]}
        original = lambda *a: '<div><div class="fr-texto" data-b="0" style="x">F</div></div>'
        p = {"cenas": [cena], "palavras": [{"w": "chuva", "s": 2.5, "b": 0}]}
        html = M.cena_com_numero(p, cena, bat, original)
        self.assertIn("data-primeira", html)
        self.assertIn('data-t="2.5"', html)
        self.assertIn("display:none", html)
        self.assertNotIn("data-primeira", M.cena_com_numero(dict(p, cenas=[{}]), cena, bat, original))


class Som(unittest.TestCase):
    def test_erro_na_medicao_nao_derruba_o_video(self):
        self.assertEqual(F.filtro_volume("nao_existe.wav"), "")

    @unittest.skipUnless(shutil.which("ffmpeg"), "sem ffmpeg")
    def test_volume_chega_ao_alvo(self):
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "a.wav"
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=f=400:d=6,volume=2dB", str(wav)], check=True)
            self.assertLess(abs(F.medir_som(wav, F.filtro_volume(wav)) - F.ALVO_LUFS), 0.5)


if __name__ == "__main__":
    unittest.main()
