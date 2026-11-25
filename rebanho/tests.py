import time
from types import SimpleNamespace
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies")
class AlterarStatusTests(SimpleTestCase):
    def setUp(self):
        sessao = self.client.session
        sessao.update({
            "sb_access_token": "tok", "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": "u1", "sb_email": "a@b.com", "sb_nome": "A", "sb_cargo": "operador",
        })
        sessao.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key
        self.url = reverse("rebanho:alterar_status", args=[7])

    def _update(self, linhas=1):
        """Troca o ORM: `Vaca.objects.filter(...).update(...)` devolve `linhas`."""
        patcher = mock.patch("rebanho.views.Vaca.objects")
        objetos = patcher.start()
        self.addCleanup(patcher.stop)
        objetos.filter.return_value.update.return_value = linhas
        return objetos

    def test_define_o_estado_pedido_com_um_unico_update(self):
        objetos = self._update()

        self.client.post(self.url, {"ativa": "0"})

        objetos.filter.assert_called_once_with(pk=7)
        objetos.filter.return_value.update.assert_called_once_with(vac_ativa=False)
        # Sem SELECT antes: só o UPDATE.
        objetos.get.assert_not_called()

    def test_repetir_o_mesmo_pedido_nao_inverte_de_volta(self):
        objetos = self._update()
        for _ in range(2):
            self.client.post(self.url, {"ativa": "1"})
        chamadas = objetos.filter.return_value.update.call_args_list
        self.assertEqual(chamadas, [mock.call(vac_ativa=True)] * 2)

    def test_ajax_devolve_json_com_o_novo_estado(self):
        self._update()
        resposta = self.client.post(self.url, {"ativa": "1"}, headers={"X-Requested-With": "XMLHttpRequest"})
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json(), {"ativa": True})

    def test_sem_js_volta_para_a_lista_mantendo_os_filtros(self):
        self._update()
        resposta = self.client.post(self.url, {"ativa": "0", "next": "/rebanho/?status=ativa"})
        self.assertRedirects(resposta, "/rebanho/?status=ativa", fetch_redirect_response=False)

    def test_next_de_outro_site_e_ignorado(self):
        self._update()
        resposta = self.client.post(self.url, {"ativa": "0", "next": "https://malicioso.example/"})
        self.assertRedirects(resposta, reverse("rebanho:consultar_vaca"), fetch_redirect_response=False)

    def test_valor_invalido_e_recusado(self):
        objetos = self._update()
        for valor in (None, "", "2", "true"):
            with self.subTest(valor=valor):
                dados = {} if valor is None else {"ativa": valor}
                self.assertEqual(self.client.post(self.url, dados).status_code, 400)
        objetos.filter.assert_not_called()

    def test_vaca_inexistente_da_404(self):
        self._update(linhas=0)
        self.assertEqual(self.client.post(self.url, {"ativa": "1"}).status_code, 404)

    def test_so_aceita_post_e_exige_login(self):
        self.assertEqual(self.client.get(self.url).status_code, 405)
        self.client.cookies.clear()
        self.assertEqual(self.client.post(self.url, {"ativa": "1"}).status_code, 302)


@override_settings(SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies")
class ListaRebanhoTests(SimpleTestCase):
    class _Consulta(list):
        """Lista que aceita os .filter() que a view encadeia, sem tocar no banco."""

        def filter(self, *args, **kwargs):
            return self

    def setUp(self):
        sessao = self.client.session
        sessao.update({
            "sb_access_token": "tok", "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": "u1", "sb_email": "a@b.com", "sb_nome": "A", "sb_cargo": "operador",
        })
        sessao.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key

    def _vaca(self, vac_id, nome, ativa):
        colares = SimpleNamespace(all=lambda: [])
        return SimpleNamespace(
            vac_id=vac_id, vac_nome=nome, vac_nascimento=None, vac_rac=None,
            vac_ativa=ativa, colares=colares,
        )

    def _abrir(self, vacas, query=""):
        with mock.patch("rebanho.views.Vaca.objects") as vaca_objs, \
                mock.patch("rebanho.views.Raca.objects") as raca_objs:
            cadeia = vaca_objs.select_related.return_value.prefetch_related.return_value.order_by
            cadeia.return_value = self._Consulta(vacas)
            raca_objs.order_by.return_value = []
            return self.client.get(reverse("rebanho:consultar_vaca") + query)

    def test_botao_e_selo_refletem_o_estado_de_cada_vaca(self):
        tela = self._abrir([self._vaca(1, "Mimosa", True), self._vaca(2, "Flor", False)])

        html = tela.content.decode()
        linha_ativa, linha_inativa = (l for l in html.split("<tr data-vaca-row>")[1:])

        # Ativa: selo verde, botão "Inativar", e o formulário pede ativa=0.
        self.assertIn("badge badge--ok", linha_ativa)
        self.assertIn(">Inativar</button>", linha_ativa)
        self.assertIn('name="ativa" value="0"', linha_ativa)
        # Inativa: selo neutro, botão "Ativar", e o formulário pede ativa=1.
        self.assertNotIn("badge--ok", linha_inativa)
        self.assertIn(">Ativar</button>", linha_inativa)
        self.assertIn('name="ativa" value="1"', linha_inativa)

    def test_filtro_de_status_vai_para_o_script(self):
        tela = self._abrir([], query="?status=ativa")
        self.assertContains(tela, 'data-filtro-status="ativa"')
        self.assertContains(tela, "js/rebanho.js")
