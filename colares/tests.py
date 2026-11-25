import time
from datetime import datetime, timedelta, timezone as tz
from types import SimpleNamespace
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from . import services

AGORA = datetime(2026, 11, 24, 12, 0, tzinfo=tz.utc)


class RegrasTests(SimpleTestCase):
    def test_coleira_sem_vaca_fica_inativa_qualquer_que_seja_a_leitura(self):
        for data_hora in (None, AGORA, AGORA - timedelta(days=3)):
            with self.subTest(data_hora=data_hora):
                self.assertEqual(services.situacao_leitura(data_hora, AGORA, vinculada=False), "inativa")

    def test_situacao_da_leitura(self):
        casos = [
            (None, "sem_leitura"),
            (AGORA - timedelta(minutes=5), "em_dia"),
            (AGORA - services.LIMITE_LEITURA, "em_dia"),                      # no limite ainda vale
            (AGORA - services.LIMITE_LEITURA - timedelta(seconds=1), "atrasada"),
            (AGORA - timedelta(days=3), "atrasada"),
        ]
        for data_hora, esperado in casos:
            with self.subTest(data_hora=data_hora):
                self.assertEqual(services.situacao_leitura(data_hora, AGORA), esperado)

    def test_temperatura_anormal(self):
        self.assertFalse(services.temperatura_anormal(None))     # sem leitura não é "anormal"
        self.assertFalse(services.temperatura_anormal(38.5))
        self.assertFalse(services.temperatura_anormal(37.5))     # limites da faixa são aceitos
        self.assertFalse(services.temperatura_anormal(39.5))
        self.assertTrue(services.temperatura_anormal(40.2))
        self.assertTrue(services.temperatura_anormal(36.9))


def _colar(col_id, vaca=None, temp=None, hora=None):
    return SimpleNamespace(col_id=col_id, col_vac=vaca, col_temperatura=temp, col_data_hora=hora)


class MontarListaTests(SimpleTestCase):
    COLARES = [
        _colar(1, vaca="Mimosa", temp=38.4, hora=AGORA - timedelta(minutes=3)),
        _colar(2, vaca="Serena", temp=40.8, hora=AGORA - timedelta(minutes=10)),
        _colar(3, vaca="Flor", temp=38.0, hora=AGORA - timedelta(hours=5)),
        _colar(4),  # nova: sem vaca, sem leitura
        _colar(5, temp=38.0, hora=AGORA - timedelta(minutes=5)),  # desvinculada: ainda tem leitura recente
        _colar(6, vaca="Estrela"),  # vinculada, mas nunca reportou
    ]

    def montar(self, **filtros):
        with mock.patch("colares.services.Colar.objects") as objetos:
            objetos.select_related.return_value.order_by.return_value = self.COLARES
            return services.montar_lista(agora=AGORA, **filtros)

    def test_resumo_nao_muda_com_os_filtros(self):
        _, completo = self.montar()
        _, filtrado = self.montar(vinculo="disponivel")
        self.assertEqual(completo, filtrado)
        # "sem leitura recente" = só as em uso (3 atrasada, 6 sem leitura); as inativas não contam.
        self.assertEqual(completo, {
            "total": 6, "vinculadas": 4, "disponiveis": 2, "sem_leitura_recente": 2, "anormais": 1,
        })

    def test_coleira_sem_vaca_aparece_como_inativa(self):
        linhas, _ = self.montar()
        por_id = {l["colar"].col_id: l["leitura"] for l in linhas}
        self.assertEqual(por_id[4], "inativa")   # sem vaca e sem leitura
        self.assertEqual(por_id[5], "inativa")   # sem vaca, mesmo com leitura recente
        self.assertEqual(por_id[6], "sem_leitura")

    def test_filtro_de_vinculo(self):
        linhas, _ = self.montar(vinculo="disponivel")
        self.assertEqual([l["colar"].col_id for l in linhas], [4, 5])
        linhas, _ = self.montar(vinculo="vinculada")
        self.assertEqual([l["colar"].col_id for l in linhas], [1, 2, 3, 6])

    def test_filtro_de_leitura(self):
        casos = (("em_dia", [1, 2]), ("atrasada", [3]), ("sem_leitura", [6]), ("inativa", [4, 5]))
        for codigo, ids in casos:
            with self.subTest(leitura=codigo):
                linhas, _ = self.montar(leitura=codigo)
                self.assertEqual([l["colar"].col_id for l in linhas], ids)

    def test_filtros_combinam_e_valor_desconhecido_e_ignorado(self):
        linhas, _ = self.montar(vinculo="vinculada", leitura="em_dia")
        self.assertEqual([l["colar"].col_id for l in linhas], [1, 2])
        linhas, _ = self.montar(vinculo="xyz", leitura="xyz")
        self.assertEqual(len(linhas), 6)


class VincularTests(SimpleTestCase):
    """Regras de vincular/desvincular, com o ORM simulado."""

    def _orm(self, vaca=None, ja_tem_coleira=False, linhas_atualizadas=1):
        vacas = mock.patch("colares.services.Vaca.objects").start()
        colares = mock.patch("colares.services.Colar.objects").start()
        self.addCleanup(mock.patch.stopall)
        mock.patch("colares.services.transaction.atomic").start()
        vacas.select_for_update.return_value.filter.return_value.first.return_value = vaca
        colares.filter.return_value.exists.return_value = ja_tem_coleira
        colares.filter.return_value.update.return_value = linhas_atualizadas
        return vacas, colares

    def test_vincula_a_vaca_ativa_sem_coleira(self):
        _, colares = self._orm(vaca="Mimosa")
        self.assertEqual(services.vincular(5, 9), "Mimosa")
        colares.filter.assert_any_call(pk=5, col_vac__isnull=True)

    def test_recusa_vaca_inexistente_ou_inativa(self):
        self._orm(vaca=None)
        with self.assertRaisesMessage(services.ErroColar, "vaca ativa"):
            services.vincular(5, 9)

    def test_recusa_vaca_que_ja_tem_coleira(self):
        self._orm(vaca="Mimosa", ja_tem_coleira=True)
        with self.assertRaisesMessage(services.ErroColar, "já tem uma coleira"):
            services.vincular(5, 9)

    def test_recusa_coleira_que_ja_foi_vinculada_por_outra_pessoa(self):
        self._orm(vaca="Mimosa", linhas_atualizadas=0)
        with self.assertRaisesMessage(services.ErroColar, "não está disponível"):
            services.vincular(5, 9)

    def test_nova_coleira_nasce_sem_leitura(self):
        with mock.patch("colares.services.Colar.objects") as objetos:
            services.criar_coleira()
        # None explícito: sem isso o db_default gravaria now() e ela pareceria ter reportado.
        objetos.create.assert_called_once_with(col_data_hora=None)

    def test_desvincular_devolve_a_vaca_que_tinha(self):
        colares = mock.patch("colares.services.Colar.objects").start()
        self.addCleanup(mock.patch.stopall)
        colares.select_related.return_value.filter.return_value.first.return_value = _colar(5, vaca="Mimosa")

        self.assertEqual(services.desvincular(5), "Mimosa")
        colares.filter.return_value.update.assert_called_once_with(col_vac=None)

    def test_desvincular_coleira_inexistente(self):
        colares = mock.patch("colares.services.Colar.objects").start()
        self.addCleanup(mock.patch.stopall)
        colares.select_related.return_value.filter.return_value.first.return_value = None
        with self.assertRaises(services.ErroColar):
            services.desvincular(99)


@override_settings(SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies")
class ViewsTests(SimpleTestCase):
    def setUp(self):
        sessao = self.client.session
        sessao.update({
            "sb_access_token": "tok", "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": "u1", "sb_email": "a@b.com", "sb_nome": "A", "sb_cargo": "operador",
        })
        sessao.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key

    RESUMO = {"total": 0, "vinculadas": 0, "disponiveis": 0, "sem_leitura_recente": 0, "anormais": 0}

    def _get_index(self, linhas=(), livres=(), url=None):
        """Abre a tela com o acesso ao banco simulado."""
        with mock.patch("colares.views.services.montar_lista", return_value=(list(linhas), self.RESUMO)),                 mock.patch("colares.views.services.vacas_sem_coleira", return_value=list(livres)):
            return self.client.get(url or reverse("colares:index"))

    def _mensagens(self, resposta):
        # Segue o redirect para ler as mensagens que a tela mostra.
        return [str(m) for m in self._get_index(url=resposta.url).context["messages"]]

    def test_tela_mostra_acoes_conforme_o_estado_de_cada_coleira(self):
        class Vaca:
            vac_id = 1

            def __str__(self):
                return "Mimosa"

        class VacaLivre(Vaca):
            vac_id = 2

            def __str__(self):
                return "Flor"

        linhas = [
            {"colar": _colar(1), "vaca": Vaca(), "temperatura": 40.8, "anormal": True,
             "data_hora": AGORA, "leitura": "em_dia", "leitura_label": "Em dia"},
            {"colar": _colar(2), "vaca": None, "temperatura": None, "anormal": False,
             "data_hora": None, "leitura": "sem_leitura", "leitura_label": "Sem leitura"},
        ]
        tela = self._get_index(linhas, livres=[VacaLivre()])

        self.assertContains(tela, "COL-0001")
        self.assertNotContains(tela, "40,8")                                   # sem coluna de temperatura
        self.assertContains(tela, reverse("colares:desvincular", args=[1]))   # vinculada -> desvincular
        self.assertContains(tela, reverse("colares:vincular", args=[2]))      # livre -> vincular
        self.assertContains(tela, "Flor")                                      # opção de vaca livre

    def test_tela_vazia(self):
        self.assertContains(self._get_index(), "Nenhuma coleira encontrada.")

    def test_exige_login(self):
        self.client.cookies.clear()
        for nome, args in (("index", []), ("criar", []), ("vincular", [1]), ("desvincular", [1])):
            resposta = self.client.get(reverse(f"colares:{nome}", args=args))
            self.assertEqual(resposta.status_code, 302)
            self.assertIn("/?next=", resposta.url)

    def test_acoes_so_aceitam_post(self):
        for nome, args in (("criar", []), ("vincular", [1]), ("desvincular", [1])):
            self.assertEqual(self.client.get(reverse(f"colares:{nome}", args=args)).status_code, 405)

    @mock.patch("colares.views.services.vincular")
    def test_vincular_ok(self, vincular):
        vincular.return_value = "Mimosa"
        resposta = self.client.post(reverse("colares:vincular", args=[5]), {"vaca": "9"})
        vincular.assert_called_once_with(5, 9)
        self.assertEqual(self._mensagens(resposta), ["COL-0005 vinculada a Mimosa."])

    @mock.patch("colares.views.services.vincular")
    def test_vincular_sem_escolher_vaca(self, vincular):
        resposta = self.client.post(reverse("colares:vincular", args=[5]), {"vaca": ""})
        vincular.assert_not_called()
        self.assertEqual(self._mensagens(resposta), ["Selecione uma vaca para vincular."])

    @mock.patch("colares.views.services.vincular")
    def test_vincular_mostra_o_motivo_da_recusa(self, vincular):
        vincular.side_effect = services.ErroColar("Mimosa já tem uma coleira. Desvincule-a antes.")
        resposta = self.client.post(reverse("colares:vincular", args=[5]), {"vaca": "9"})
        self.assertEqual(self._mensagens(resposta), ["Mimosa já tem uma coleira. Desvincule-a antes."])

    @mock.patch("colares.views.services.desvincular")
    def test_desvincular(self, desvincular):
        desvincular.return_value = "Mimosa"
        resposta = self.client.post(reverse("colares:desvincular", args=[5]))
        self.assertEqual(self._mensagens(resposta), ["COL-0005 desvinculada de Mimosa."])

    @mock.patch("colares.views.services.vincular")
    @mock.patch("colares.views.services.criar_coleira")
    def test_criar_ja_vinculando(self, criar, vincular):
        criar.return_value = SimpleNamespace(col_id=12)
        vincular.return_value = "Flor"
        resposta = self.client.post(reverse("colares:criar"), {"vaca": "4"})
        vincular.assert_called_once_with(12, 4)
        self.assertEqual(self._mensagens(resposta), ["COL-0012 cadastrada e vinculada a Flor."])

    @mock.patch("colares.views.services.vincular")
    @mock.patch("colares.views.services.criar_coleira")
    def test_criar_avisa_quando_nao_consegue_vincular(self, criar, vincular):
        criar.return_value = SimpleNamespace(col_id=12)
        vincular.side_effect = services.ErroColar("Selecione uma vaca ativa.")
        resposta = self.client.post(reverse("colares:criar"), {"vaca": "4"})
        mensagens = self._mensagens(resposta)
        self.assertIn("COL-0012 foi cadastrada, mas não vinculada", mensagens[0])

    @mock.patch("colares.views.services.criar_coleira")
    def test_criar_sem_vaca(self, criar):
        criar.return_value = SimpleNamespace(col_id=3)
        resposta = self.client.post(reverse("colares:criar"), {"vaca": ""})
        self.assertEqual(self._mensagens(resposta), ["COL-0003 cadastrada."])

    @mock.patch("colares.views.services.desvincular")
    def test_next_externo_e_ignorado(self, desvincular):
        desvincular.return_value = None
        resposta = self.client.post(
            reverse("colares:desvincular", args=[5]), {"next": "https://malicioso.example/"},
        )
        self.assertRedirects(resposta, reverse("colares:index"), fetch_redirect_response=False)

    @mock.patch("colares.views.services.desvincular")
    def test_next_local_mantem_os_filtros(self, desvincular):
        desvincular.return_value = "Mimosa"
        resposta = self.client.post(
            reverse("colares:desvincular", args=[5]), {"next": "/colares/?vinculo=vinculada"},
        )
        self.assertRedirects(resposta, "/colares/?vinculo=vinculada", fetch_redirect_response=False)
