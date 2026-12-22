# -*- coding: utf-8 -*-
import base64
import os
import unittest
from datetime import timedelta
from unittest.mock import patch

os.environ.pop("DATABASE_URL", None)
os.environ.setdefault("IG_VERIFY_TOKEN", "teste")
os.environ.setdefault("IG_ACCESS_TOKEN", "teste")

import radar
import videos
import webhook_ig

SENHA = "senha-de-teste-123"
COMPLETA = "Retiro, Volta Redonda\nhoje 17h30\nfui eu que gravei\nAutorizo publicar\nquero crédito"


def evento(mid, texto=None, tipo=None, **extra):
    m = {"mid": mid, **extra}
    if texto:
        m["text"] = texto
    if tipo:
        m["attachments"] = [{"type": tipo, "payload": {"url": f"https://cdn.test/{mid}"}}]
    return {"entry": [{"messaging": [{"sender": {"id": "u1"}, "message": m}]}]}


class Base(unittest.TestCase):
    def setUp(self):
        videos._MEMORIA.clear()
        radar._EVENTOS.clear()
        self.enviadas = []
        for alvo, novo in (("_enviar", lambda uid, t: self.enviadas.append(t)),
                           ("_username", lambda uid: "maria"),
                           ("_segue_perfil", lambda uid: True)):
            p = patch.object(webhook_ig, alvo, novo)
            p.start()
            self.addCleanup(p.stop)
        p = patch.object(webhook_ig.dados, "previsao_hoje", side_effect=RuntimeError)
        self.previsao = p.start()
        self.addCleanup(p.stop)

    def manda(self, *a, **k):
        webhook_ig._processar(evento(*a, **k))


class LeituraTest(unittest.TestCase):
    def test_autorizacao(self):
        for t in ("Autorizo publicar", "pode postar", "não gravei mas autorizo", "Autorizado!"):
            self.assertIs(videos.autorizacao(t), True, t)
        for t in ("não autorizo", "Nao pode publicar", "não quero que publique", "não publiquem"):
            self.assertIs(videos.autorizacao(t), False, t)
        for t in ("Retiro", "pode publicar meu vídeo?", "olha a chuva"):
            self.assertIsNone(videos.autorizacao(t), t)

    def test_autoria(self):
        self.assertIs(videos.autoria("fui eu"), True)
        self.assertIs(videos.autoria("não fui eu que gravei"), False)
        self.assertIs(videos.autoria("recebi no grupo"), False)
        self.assertIsNone(videos.autoria("Resende 17h"))

    def test_horario_local_credito(self):
        for t in ("17h", "17h30", "17:30", "às 5 horas", "agora"):
            self.assertTrue(videos.horario(t), t)
        self.assertFalse(videos.horario("Retiro"))
        self.assertEqual(videos.local("aqui no Retiro em Volta Redonda, autorizo"), "Retiro, Volta Redonda")
        self.assertEqual(videos.local("moro em Resende"), "Resende")
        self.assertIsNone(videos.local("sim, autorizo"))
        self.assertIs(videos.credito("não quero crédito"), False)
        self.assertIs(videos.credito("pode por @maria"), True)


class FluxoTest(Base):
    def test_video_sem_texto_responde_e_completa(self):
        self.manda("v1", tipo="video")
        self.assertEqual(self.enviadas, [videos.MSG_RECEBIDO])
        self.manda("t1", COMPLETA)
        self.assertEqual(self.enviadas[-1], videos.MSG_PRONTO)
        doc = videos.listar()[0]
        self.assertEqual((doc["status"], doc["local"]), ("pronto", "Retiro, Volta Redonda"))
        self.assertIn("@maria", videos.legenda(doc))

    def test_partes_e_lembrete(self):
        self.manda("v1", tipo="video")
        self.manda("t1", "Resende, 17h")
        self.assertNotIn("bairro", self.enviadas[-1])
        self.assertIn("Autorizo", self.enviadas[-1])
        self.manda("t2", "sim, autorizo")
        self.assertEqual(self.enviadas[-1], videos.MSG_PRONTO)

    def test_varios_videos_perguntam_uma_vez(self):
        for i in range(3):
            self.manda(f"v{i}", tipo="video")
        self.manda("v0", tipo="video")
        self.assertEqual(len(self.enviadas), 1)
        self.assertEqual(len(videos.listar()[0]["videos"]), 3)

    def test_autorizacao_nao_vale_para_video_posterior(self):
        self.manda("v1", tipo="video")
        self.manda("t1", "autorizo")
        self.manda("v2", tipo="video")
        docs = videos.listar()
        self.assertEqual(len(docs), 2)
        self.assertEqual(sorted(d["autorizado"] for d in docs), [False, True])

    def test_desistencia_depois_de_pronto(self):
        self.manda("v1", tipo="video")
        self.manda("t1", COMPLETA)
        self.manda("t2", "não autorizo mais")
        self.assertEqual(self.enviadas[-1], videos.MSG_RECUSA)
        self.assertEqual(videos.listar(), [])

    def test_video_de_terceiro_nunca_fica_pronto(self):
        self.manda("v1", tipo="video")
        self.manda("t1", "Resende 17h, recebi no grupo, autorizo")
        self.assertEqual(videos.listar()[0]["status"], "terceiros")

    def test_envio_cancelado_sai_da_lista(self):
        self.manda("v1", tipo="video")
        self.manda("v1", is_deleted=True)
        self.assertEqual(videos.listar(), [])

    def test_previsao_continua_funcionando(self):
        self.manda("t1", "Retiro")                      # sem video
        self.assertEqual(self.previsao.call_count, 1)
        self.manda("v1", tipo="video")
        self.manda("t2", "RADAR Resende")               # comando no meio
        self.assertIn("Radar", self.enviadas[-1])
        doc = videos.listar()[0]
        velho = (videos._agora() - timedelta(hours=2)).isoformat()
        videos._MEMORIA[doc["id"]]["atualizado"] = velho
        self.manda("t3", "Retiro")                      # conversa ja esfriou
        self.assertEqual(self.previsao.call_count, 2)

    def test_reel_compartilhado_e_foto_sao_ignorados(self):
        self.manda("r1", tipo="ig_reel")
        self.manda("f1", tipo="image")
        self.assertEqual((self.enviadas, videos.listar()), ([], []))


class PainelTest(Base):
    def pede(self, metodo="get", url="/videos", senha=SENHA, **k):
        h = {"Authorization": "Basic " + base64.b64encode(f"pablo:{senha}".encode()).decode()}
        return getattr(webhook_ig.app.test_client(), metodo)(url, headers=h, **k)

    def test_acesso(self):
        with patch.dict(os.environ, {"VIDEOS_SENHA": ""}):
            self.assertEqual(self.pede().status_code, 404)
        with patch.dict(os.environ, {"VIDEOS_SENHA": SENHA}):
            self.assertEqual(webhook_ig.app.test_client().get("/videos").status_code, 401)
            self.assertEqual(self.pede(senha="errada").status_code, 401)
            self.assertEqual(self.pede().status_code, 200)
            self.assertEqual(webhook_ig.app.test_client().get("/webhook").status_code, 403)

    def test_lista_escapa_texto_e_botao_funciona(self):
        self.manda("v1", tipo="video")
        self.manda("t1", COMPLETA + "\n<script>x</script>")
        with patch.dict(os.environ, {"VIDEOS_SENHA": SENHA}):
            from videos_painel import _chave
            html = self.pede().get_data(as_text=True)
            self.assertIn("Pronto para você assistir", html)
            self.assertNotIn("<script>", html)
            url = "/videos/" + videos.listar()[0]["id"]
            self.assertEqual(self.pede("post", url, data={"status": "publicado"}).status_code, 403)
            r = self.pede("post", url, data={"status": "publicado", "chave": _chave()})
            self.assertEqual(r.status_code, 303)
        self.assertEqual(videos.listar(), [])


if __name__ == "__main__":
    unittest.main()
