"""Teste sem rede do rodízio de cidade e dos encerramentos regionais."""
import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "reels"))
sys.path.insert(0, str(ROOT / "estudio"))
from coletar_tempo import ANGRA_DOS_REIS, CIDADES, MAIORES, cidades_para_publicacao
from regional import escolher_destaque, preparar_boletim


def fixture():
    return [{"nome": nome, "max": 28 + (i % 3), "min": 19,
             "chuva_mm": 0, "rajada_kmh": 20} for i, (nome, _, _) in enumerate(CIDADES)]


class RodizioRegional(unittest.TestCase):
    def test_onze_municipios_em_onze_dias_por_turno(self):
        inicio = date(2026, 11, 16)
        vistos_bira, vistos_bia = set(), set()
        for i in range(len(CIDADES)):
            dia = inicio + timedelta(days=i)
            manha = escolher_destaque(fixture(), dia, "bira")
            tarde = escolher_destaque(fixture(), dia, "bia")
            self.assertEqual(len(manha), 5)
            self.assertEqual(len({c["nome"] for c in manha}), 5)
            self.assertEqual(len(tarde), 5)
            self.assertNotEqual(manha[0]["nome"], tarde[0]["nome"])
            vistos_bira.add(manha[0]["nome"])
            vistos_bia.add(tarde[0]["nome"])
            for quadro in (manha, tarde):
                self.assertIn('Valença', {c['nome'] for c in quadro})
                self.assertEqual(len({c['nome'] for c in quadro}), 5)
                self.assertGreaterEqual(len({c['nome'] for c in quadro} & set(MAIORES)), 3)
        self.assertEqual(vistos_bira, {x[0] for x in CIDADES})
        self.assertEqual(vistos_bia, vistos_bira)

    def test_angra_abre_sextas_e_domingos_nos_dois_turnos(self):
        angra = ANGRA_DOS_REIS[0]
        for i in range(28):
            dia = date(2027, 1, 1) + timedelta(days=i)
            coletadas = {c[0] for c in cidades_para_publicacao(dia)}
            base = fixture() + ([{"nome": angra, "max": 31, "min": 23, "chuva_mm": 0, "rajada_kmh": 20}]
                                if angra in coletadas else [])
            for personagem in ("bira", "bia"):
                quadro = [c["nome"] for c in escolher_destaque(base, dia, personagem)]
                self.assertEqual(quadro[0] == angra, dia.weekday() in (4, 6), (dia, quadro))
                self.assertEqual(angra in quadro, dia.weekday() in (4, 6), (dia, quadro))
                self.assertEqual(len(set(quadro)), 5)
                self.assertIn("Valença", quadro)

    def test_roteiro_e_legenda_usam_cidade_selecionada(self):
        dados = {"data": "2026-11-16", "cidades": fixture()}
        with tempfile.TemporaryDirectory() as tmp:
            with patch("regional.datetime") as tempo:
                tempo.now.return_value.date.return_value = date(2026, 11, 16)
                _, cidades, batidas = preparar_boletim(dados, "bira", tmp)
            meta = json.loads((Path(tmp) / "REEL.metadata.json").read_text())
            legenda = (Path(tmp) / "LEGENDA.txt").read_text()
            self.assertIn(cidades[0]["nome"], batidas[0]["fala"])
            self.assertEqual(meta["cidade_destaque"], cidades[0]["nome"])
            self.assertIn(cidades[0]["nome"], legenda.splitlines()[0])
            self.assertIn('Valença', legenda)
            self.assertIn('Valença', ' '.join(b['fala'] for b in batidas))
            self.assertEqual(meta["cta"], batidas[-1]["fala"])
            self.assertEqual(len([b for b in batidas if b["tipo"] == "cta"]), 1)

    def test_encerramento_fixo_em_ambos_os_turnos_e_chuva_intensa(self):
        esperado = "Digite o nome da sua cidade aqui embaixo que eu te envio a previsão atualizada."
        for personagem in ("bira", "bia"):
            for chuva in (0, 60):
                dados = {"data": "2026-11-16", "cidades": fixture()}
                dados["cidades"][0]["chuva_mm"] = chuva
                with self.subTest(personagem=personagem, chuva=chuva), tempfile.TemporaryDirectory() as tmp:
                    with patch("regional.datetime") as tempo:
                        tempo.now.return_value.date.return_value = date(2026, 11, 16)
                        _, _, batidas = preparar_boletim(dados, personagem, tmp)
                    self.assertIn('Valença', ' '.join(b['fala'] for b in batidas))
                    self.assertIn('Valença', (Path(tmp) / 'LEGENDA.txt').read_text())
                    self.assertEqual(batidas[-1]["fala"], esperado)
                    self.assertEqual(batidas[-1]["tipo"], "cta")
                    self.assertEqual(batidas[-1]["dados"]["chamada"], "DIGITE SUA CIDADE")
                    self.assertEqual(sum(b["fala"] == esperado for b in batidas), 1)


if __name__ == "__main__":
    unittest.main()
