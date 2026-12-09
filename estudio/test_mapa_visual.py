import unittest
from mapa_visual import momentos, metric, cena_mapa


class MapaTest(unittest.TestCase):
    def test_nome_completo_e_batida(self):
        p = {'palavras': [{'w':w,'s':i,'b':1} for i,w in enumerate('Barra do Piraí, trinta; Barra Mansa, vinte.'.split())]}
        p['palavras'].insert(0, {'w':'Valença','s':0,'b':0})
        cidades = [{'nome':'Barra Mansa'},{'nome':'Barra do Piraí'},{'nome':'Valença'}]
        self.assertEqual(momentos(p, {'batidas':[1]}, cidades), [{'index':1,'time':0},{'index':0,'time':4}])

    def test_dado_ausente_nao_vira_zero(self):
        self.assertEqual(metric({},'chuva_mm',' mm'), '—')
        self.assertEqual(metric({'chuva_mm':float('nan')},'chuva_mm',' mm'), '—')
        self.assertEqual(metric({'chuva_mm':0},'chuva_mm',' mm'), '0 mm')

    def test_cidade_sem_malha_bloqueia(self):
        with self.assertRaises(ValueError):
            cena_mapa({}, {'batidas':[0]}, [{'dados':{'cidades':[{'nome':'Inexistente'}]}}])


if __name__=='__main__':
    unittest.main()
