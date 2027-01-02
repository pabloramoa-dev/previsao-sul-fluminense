import copy
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'reels'),str(Path(__file__).resolve().parent)]
from detalhes_previsao import detalhes
from mapa_visual import comparacao, chuva_label
import coletar_tempo as coleta
from regional import preparar_boletim

def resposta():
    return {'daily':{'time':['2026-12-09','2026-12-10'],'temperature_2m_max':[29.9,31.3]},
            'max_ontem':28.0,'hourly':{'precipitation':[0.0]*48}}

class DetalhesTest(unittest.TestCase):
    def test_comparacao_sem_arredondamento_previo(self):
        self.assertEqual(detalhes(resposta(),1)['delta_max'],1.4)
        self.assertEqual(detalhes(resposta(),0)['delta_max'],1.9)
        self.assertEqual(detalhes(resposta(),0)['comparacao_referencia'],'ontem')
        r=resposta();r['daily']['temperature_2m_max'][1]=28.5
        self.assertEqual(detalhes(r,1)['delta_max'],-1.4)

    def test_periodos_locais_e_madrugada(self):
        r=resposta()
        for h in (0,6,12,18):r['hourly']['precipitation'][24+h]=.5
        d=detalhes(r,1)
        self.assertEqual(d['chuva_periodo'],'MADRUGADA / MANHÃ / TARDE / NOITE')
        self.assertEqual(d['chuva_fala'],'Chuva de madrugada, pela manhã, à tarde e à noite')

    def test_falta_nao_e_seco(self):
        for value in (None,float('nan'),float('inf'),-1):
            r=resposta();r['hourly']['precipitation'][25]=value
            self.assertNotIn('chuva_fala',detalhes(r,1))
        r=resposta();r['hourly']['precipitation']=[]
        self.assertNotIn('chuva_fala',detalhes(r,1))
        self.assertEqual(detalhes(resposta(),1)['chuva_periodo'],'SEM CHUVA SIGNIFICATIVA')
        r=resposta();r.pop('max_ontem')
        self.assertNotIn('delta_max',detalhes(r,0))
        self.assertIn('INDISPONÍVEL',comparacao({}))
        self.assertEqual(chuva_label({'chuva_mm':2}),'CHUVA NO DIA: 2 mm')

    def test_horas_explicitas_nao_confundem_dias(self):
        r=resposta();r['hourly']={'time':['2026-12-10T%02d:00'%h for h in range(24)],'precipitation':[0]*24}
        r['hourly']['precipitation'][18]=2
        self.assertEqual(detalhes(r,1)['chuva_periodo'],'NOITE')

    def test_past_days_isolado(self):
        hoje=datetime.now(ZoneInfo(coleta.TZ)).date()
        r={'daily':{'time':[(hoje+timedelta(days=i)).isoformat() for i in (-1,0,1)],'temperature_2m_max':[27,29.9,31.3]},'hourly':{'precipitation':[.1]*72}}
        with patch.object(coleta,'_get_json',return_value=copy.deepcopy(r)):
            dados=coleta._openmeteo(coleta.CIDADES[:1],2,10)[0]
        self.assertEqual(dados['max_ontem'],27)
        self.assertEqual(dados['daily']['temperature_2m_max'],[29.9,31.3])
        self.assertEqual(len(dados['hourly']['precipitation']),48)

    def test_legenda_publicada_tem_busca_natural_sem_hashtags(self):
        for personagem, quando, chuva in (("bira", "hoje", 2), ("bia", "amanhã", 65)):
            with self.subTest(personagem=personagem), tempfile.TemporaryDirectory() as tmp:
                cidades = [dict(nome=n, min=20, max=31.3, chuva_mm=chuva, cond="chuva")
                           for n, _, _ in coleta.CIDADES]
                _, visiveis, batidas = preparar_boletim(
                    {"data": "2026-12-16", "cidades": cidades, "fonte": "open-meteo"},
                    personagem, tmp)
                legenda = (Path(tmp) / "LEGENDA.txt").read_text(encoding="utf-8")
                self.assertTrue(legenda.startswith(
                    f"Previsão do tempo no Sul Fluminense {quando} (16/12):"))
                self.assertNotRegex(legenda, r"(?<!\w)#\w+")
                for cidade in visiveis:
                    self.assertIn(cidade["nome"], legenda)
                self.assertIn("Valença", legenda)
                self.assertIn("Open-Meteo", legenda)
                self.assertIn("Siga @previsaosulflu", legenda)
                self.assertEqual(batidas[-1]["fala"], "Digite o nome da sua cidade aqui embaixo que eu te envio a previsão atualizada.")

    def test_cidades_separadas_valenca_alerta_e_cta(self):
        cidades=[dict(nome=n,min=20,max=31.3,chuva_mm=2,cond='chuva',**detalhes(resposta(),1)) for n,_,_ in coleta.CIDADES]
        cidades[0]['chuva_mm']=65
        with tempfile.TemporaryDirectory() as tmp:
            _,visiveis,batidas=preparar_boletim({'data':'2026-12-10','cidades':cidades},'bia',tmp)
        self.assertEqual(len([b for b in batidas if b['tipo']=='resumo']),5)
        self.assertIn('Valença',[c['nome'] for c in visiveis])
        self.assertIn('Grande volume',batidas[0]['fala'])
        self.assertEqual(batidas[-1]['tipo'],'cta')
        # Boletim útil: variação menor que 3 graus em relação a ontem não é falada.
        self.assertNotIn('um vírgula quatro',batidas[1]['fala'])

if __name__=='__main__': unittest.main()
