import time
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from . import services

AGORA = timezone.make_aware(datetime(2026, 11, 25, 18, 30))


def _ontem():
    """Data passada para os lançamentos das views: "hoje 06:00" falharia se o teste rodasse de madrugada."""
    return (timezone.localdate() - timedelta(days=1)).isoformat()


class _Vaca:
    def __init__(self, vac_id, nome, ultima=None, media=None):
        self.vac_id, self.vac_nome = vac_id, nome
        self.ultima_litros, self.ultima_data, self.media_litros = ultima, None, media

    def __str__(self):
        return self.vac_nome


class LerLitrosTests(SimpleTestCase):
    def test_em_branco_e_ignorado(self):
        for texto in (None, "", "   "):
            with self.subTest(texto=texto):
                self.assertEqual(services.ler_litros(texto), (None, None))

    def test_aceita_virgula_e_ponto(self):
        self.assertEqual(services.ler_litros("18,5"), (18.5, None))
        self.assertEqual(services.ler_litros(" 18.5 "), (18.5, None))
        self.assertEqual(services.ler_litros("20"), (20.0, None))

    def test_limite_maximo(self):
        self.assertEqual(services.ler_litros(str(services.LITROS_MAX)), (float(services.LITROS_MAX), None))
        valor, erro = services.ler_litros("185")
        self.assertIsNone(valor)
        self.assertIn("confira o valor", erro)

    def test_recusa_zero_negativo_e_texto(self):
        for texto in ("0", "-3", "abc", "1,2,3", "nan", "inf"):
            with self.subTest(texto=texto):
                valor, erro = services.ler_litros(texto)
                self.assertIsNone(valor)
                self.assertTrue(erro)


class LerDataHoraTests(SimpleTestCase):
    def test_junta_data_e_hora_no_fuso_local(self):
        momento, erro = services.ler_data_hora("2026-11-25", "06:00", agora=AGORA)
        self.assertIsNone(erro)
        self.assertEqual(timezone.localtime(momento).strftime("%d/%m/%Y %H:%M"), "25/11/2026 06:00")

    def test_recusa_futuro_com_pequena_folga(self):
        self.assertIsNone(services.ler_data_hora("2026-11-25", "18:33", agora=AGORA)[1])   # dentro da folga
        self.assertIn("futuro", services.ler_data_hora("2026-11-25", "19:00", agora=AGORA)[1])
        self.assertIn("futuro", services.ler_data_hora("2026-11-26", "06:00", agora=AGORA)[1])

    def test_data_ou_hora_ausente_ou_invalida(self):
        for data, hora in (("", "06:00"), ("2026-11-25", ""), ("25/11/2026", "06:00"), ("2026-11-25", "25:00")):
            with self.subTest(data=data, hora=hora):
                momento, erro = services.ler_data_hora(data, hora, agora=AGORA)
                self.assertIsNone(momento)
                self.assertIn("Informe a data", erro)


class ValidarLancamentoTests(SimpleTestCase):
    VACAS = [_Vaca(1, "Mimosa"), _Vaca(2, "Flor"), _Vaca(3, "Estrela")]

    def validar(self, **litros):
        dados = {"data": "2026-11-25", "hora": "06:00", **litros}
        return services.validar_lancamento(dados, self.VACAS, agora=AGORA)

    def test_so_as_vacas_preenchidas_entram(self):
        _, registros, erro, erros = self.validar(litros_1="18,5", litros_3="22")
        self.assertIsNone(erro)
        self.assertEqual(erros, {})
        self.assertEqual([(v.vac_id, l) for v, l in registros], [(1, 18.5), (3, 22.0)])

    def test_nada_preenchido(self):
        _, registros, erro, _ = self.validar()
        self.assertEqual(registros, [])
        self.assertIn("pelo menos uma vaca", erro)

    def test_erro_fica_na_linha_da_vaca(self):
        _, _, erro, erros = self.validar(litros_1="18", litros_2="185")
        self.assertIsNone(erro)
        self.assertEqual(list(erros), [2])


class SalvarTests(SimpleTestCase):
    def test_pula_vaca_ja_lancada_no_mesmo_horario(self):
        mimosa, flor = _Vaca(1, "Mimosa"), _Vaca(2, "Flor")
        with mock.patch("ordenhas.services.Ordenha") as Ordenha, \
                mock.patch("ordenhas.services.transaction.atomic"):
            Ordenha.objects.filter.return_value.values_list.return_value = [2]
            gravadas, repetidas = services.salvar([(mimosa, 18.5), (flor, 20.0)], AGORA)

        self.assertEqual(gravadas, [(mimosa, 18.5)])
        self.assertEqual(repetidas, [(flor, 20.0)])
        Ordenha.assert_called_once_with(ord_vac=mimosa, ord_litros=18.5, ord_data_hora=AGORA)
        Ordenha.objects.bulk_create.assert_called_once()


@override_settings(SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies")
class ViewsTests(SimpleTestCase):
    VACAS = [_Vaca(1, "Mimosa", ultima=18.0, media=17.5), _Vaca(2, "Flor")]
    RESUMO = {"qtd": 0, "vacas": 0, "total": 0, "media": None}

    def setUp(self):
        sessao = self.client.session
        sessao.update({
            "sb_access_token": "tok", "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": "u1", "sb_email": "a@b.com", "sb_nome": "A", "sb_cargo": "operador",
        })
        sessao.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key

        for alvo, valor in (
            ("ordenhas.views.services.vacas_para_lancamento", self.VACAS),
            ("ordenhas.views.services.ordenhas_do_dia", ([], self.RESUMO)),
        ):
            patcher = mock.patch(alvo, return_value=valor)
            setattr(self, alvo.rsplit(".", 1)[1], patcher.start())
            self.addCleanup(patcher.stop)

    def _mensagens(self, resposta):
        return [str(m) for m in resposta.context["messages"]]

    def test_exige_login(self):
        self.client.cookies.clear()
        for nome, args in (("index", []), ("lancar", []), ("excluir", [1])):
            resposta = self.client.get(reverse(f"ordenhas:{nome}", args=args))
            self.assertEqual(resposta.status_code, 302)
            self.assertIn("/?next=", resposta.url)

    def test_acoes_so_aceitam_post(self):
        for nome, args in (("lancar", []), ("excluir", [1])):
            self.assertEqual(self.client.get(reverse(f"ordenhas:{nome}", args=args)).status_code, 405)

    def test_tela_lista_as_vacas_com_um_campo_cada(self):
        tela = self.client.get(reverse("ordenhas:index"))
        self.assertContains(tela, 'name="litros_1"')
        self.assertContains(tela, 'name="litros_2"')
        self.assertContains(tela, "Mimosa")
        self.assertContains(tela, "17,5 L")             # média como referência
        self.assertContains(tela, "nenhuma ainda")      # Flor nunca foi ordenhada
        self.assertContains(tela, "js/ordenha.js")
        self.assertContains(tela, 'nav__link nav__link--active" href="/ordenha/"')

    def test_sem_vacas_ativas_indica_o_cadastro(self):
        self.vacas_para_lancamento.return_value = []
        tela = self.client.get(reverse("ordenhas:index"))
        self.assertNotContains(tela, 'id="form-ordenha"')
        self.assertContains(tela, reverse("rebanho:cadastrar_vaca"))

    def test_dia_no_futuro_ou_invalido_vira_hoje(self):
        hoje = timezone.localdate()
        for valor in ("xyz", (hoje + timedelta(days=3)).isoformat()):
            with self.subTest(dia=valor):
                self.client.get(reverse("ordenhas:index"), {"dia": valor})
                self.assertEqual(self.ordenhas_do_dia.call_args.args[0], hoje)

    @mock.patch("ordenhas.views.services.salvar")
    def test_lancar_salva_e_volta_para_o_dia(self, salvar):
        salvar.side_effect = lambda registros, data_hora: (registros, [])
        ontem = timezone.localdate() - timedelta(days=1)

        resposta = self.client.post(reverse("ordenhas:lancar"), {
            "data": ontem.isoformat(), "hora": "06:00", "litros_1": "18,5", "litros_2": "",
        })

        registros, data_hora = salvar.call_args.args
        self.assertEqual([(v.vac_id, l) for v, l in registros], [(1, 18.5)])
        self.assertEqual(timezone.localtime(data_hora).strftime("%H:%M"), "06:00")
        self.assertRedirects(resposta, f"/ordenha/?dia={ontem.isoformat()}", fetch_redirect_response=False)
        mensagens = self._mensagens(self.client.get(resposta.url))
        self.assertEqual(mensagens, [f"Ordenha de {ontem:%d/%m} às 06:00 salva: 1 vaca, 18,5 L."])

    @mock.patch("ordenhas.views.services.salvar")
    def test_valor_errado_nao_salva_nada_e_mantem_o_que_foi_digitado(self, salvar):
        resposta = self.client.post(reverse("ordenhas:lancar"), {
            "data": _ontem(), "hora": "06:00", "litros_1": "18,5", "litros_2": "185",
        })

        salvar.assert_not_called()
        self.assertEqual(resposta.status_code, 200)
        self.assertContains(resposta, 'value="18,5"')
        self.assertContains(resposta, 'value="185"')
        self.assertContains(resposta, "form__input--error")
        self.assertContains(resposta, 'value="06:00"')
        self.assertIn("Nada foi salvo", self._mensagens(resposta)[0])

    @mock.patch("ordenhas.views.services.salvar")
    def test_formulario_vazio(self, salvar):
        resposta = self.client.post(reverse("ordenhas:lancar"), {"data": _ontem(), "hora": "06:00"})
        salvar.assert_not_called()
        self.assertIn("pelo menos uma vaca", self._mensagens(resposta)[0])

    @mock.patch("ordenhas.views.services.salvar")
    def test_avisa_o_que_ja_estava_lancado(self, salvar):
        salvar.side_effect = lambda registros, data_hora: ([], registros)
        resposta = self.client.post(reverse("ordenhas:lancar"), {
            "data": _ontem(), "hora": "06:00", "litros_2": "20",
        })
        mensagens = self._mensagens(self.client.get(resposta.url))
        self.assertEqual(len(mensagens), 1)
        self.assertIn("Flor", mensagens[0])
        self.assertIn("não foram lançados de novo", mensagens[0])

    @mock.patch("ordenhas.views.services.excluir")
    def test_excluir_volta_para_o_dia_aberto(self, excluir):
        excluir.return_value = SimpleNamespace(ord_vac="Mimosa", ord_litros=18.5, ord_data_hora=AGORA)
        resposta = self.client.post(reverse("ordenhas:excluir", args=[7]), {"next": "/ordenha/?dia=2026-11-25"})

        excluir.assert_called_once_with(7)
        self.assertRedirects(resposta, "/ordenha/?dia=2026-11-25", fetch_redirect_response=False)
        self.assertEqual(
            self._mensagens(self.client.get(resposta.url)),
            ["Ordenha de 25/11 às 18:30 de Mimosa (18,5 L) excluída."],
        )

    @mock.patch("ordenhas.views.services.excluir")
    def test_excluir_ignora_next_de_outro_site(self, excluir):
        excluir.side_effect = services.ErroOrdenha("Essa ordenha não existe mais.")
        resposta = self.client.post(reverse("ordenhas:excluir", args=[7]), {"next": "https://malicioso.example/"})
        self.assertRedirects(resposta, reverse("ordenhas:index"), fetch_redirect_response=False)
