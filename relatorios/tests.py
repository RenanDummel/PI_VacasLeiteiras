from datetime import date

from django.test import SimpleTestCase

from .services import (
    calcular_thi, classificar, classificar_ph, classificar_thi, classificar_umidade, serie_diaria,
)


class ClassificarTests(SimpleTestCase):
    MEDIA = 20.0

    def test_temperatura_e_producao_normais(self):
        self.assertEqual(classificar(38.5, 20.0, self.MEDIA), "ok")

    def test_febre_com_producao_normal(self):
        self.assertEqual(classificar(40.2, 20.0, self.MEDIA), "temperatura")

    def test_temperatura_baixa(self):
        self.assertEqual(classificar(36.5, 20.0, self.MEDIA), "temperatura")

    def test_producao_baixa_com_temperatura_normal(self):
        self.assertEqual(classificar(38.5, 15.0, self.MEDIA), "producao")

    def test_febre_e_producao_baixa_pede_investigacao(self):
        self.assertEqual(classificar(40.2, 15.0, self.MEDIA), "investigar")

    def test_limites_da_faixa_normal_sao_aceitos(self):
        self.assertEqual(classificar(37.5, 20.0, self.MEDIA), "ok")
        self.assertEqual(classificar(39.5, 20.0, self.MEDIA), "ok")

    def test_limite_de_producao_baixa_nao_alerta(self):
        # Exatamente 80% da média ainda não é queda de produção.
        self.assertEqual(classificar(38.5, 16.0, self.MEDIA), "ok")

    def test_sem_temperatura(self):
        self.assertEqual(classificar(None, 20.0, self.MEDIA), "sem_dados")

    def test_sem_temperatura_mas_producao_baixa(self):
        self.assertEqual(classificar(None, 10.0, self.MEDIA), "producao")

    def test_sem_ordenhas_nao_conta_como_producao_baixa(self):
        self.assertEqual(classificar(38.5, None, self.MEDIA), "ok")
        self.assertEqual(classificar(40.2, None, self.MEDIA), "temperatura")

    def test_sem_media_do_rebanho(self):
        self.assertEqual(classificar(38.5, 5.0, None), "ok")


class ClassificarUmidadeTests(SimpleTestCase):
    def test_dentro_da_faixa_ideal(self):
        self.assertEqual(classificar_umidade(65.0), "ideal")

    def test_acima_da_faixa(self):
        self.assertEqual(classificar_umidade(80.1), "alta")

    def test_abaixo_da_faixa(self):
        self.assertEqual(classificar_umidade(59.9), "baixa")

    def test_limites_da_faixa_sao_ideais(self):
        self.assertEqual(classificar_umidade(60.0), "ideal")
        self.assertEqual(classificar_umidade(80.0), "ideal")

    def test_sem_leitura(self):
        self.assertEqual(classificar_umidade(None), "sem_dados")


class ClassificarPhTests(SimpleTestCase):
    def test_dentro_da_faixa_ideal(self):
        self.assertEqual(classificar_ph(7.0), "ideal")

    def test_acima_da_faixa(self):
        self.assertEqual(classificar_ph(7.6), "alto")

    def test_abaixo_da_faixa(self):
        self.assertEqual(classificar_ph(6.4), "baixo")

    def test_limites_da_faixa_sao_ideais(self):
        self.assertEqual(classificar_ph(6.5), "ideal")
        self.assertEqual(classificar_ph(7.5), "ideal")

    def test_sem_leitura(self):
        self.assertEqual(classificar_ph(None), "sem_dados")


class CalcularThiTests(SimpleTestCase):
    def test_valores_conhecidos(self):
        self.assertEqual(calcular_thi(30.0, 70.0), 81.4)
        self.assertEqual(calcular_thi(25.0, 60.0), 72.8)

    def test_umidade_maior_eleva_o_indice(self):
        self.assertGreater(calcular_thi(30.0, 90.0), calcular_thi(30.0, 40.0))

    def test_sem_temperatura_ou_umidade(self):
        self.assertIsNone(calcular_thi(None, 70.0))
        self.assertIsNone(calcular_thi(30.0, None))
        self.assertIsNone(calcular_thi(None, None))


class ClassificarThiTests(SimpleTestCase):
    def test_conforto(self):
        self.assertEqual(classificar_thi(65.0), "conforto")
        self.assertEqual(classificar_thi(71.9), "conforto")

    def test_estresse_leve(self):
        self.assertEqual(classificar_thi(72.0), "leve")
        self.assertEqual(classificar_thi(78.9), "leve")

    def test_estresse_moderado(self):
        self.assertEqual(classificar_thi(79.0), "moderado")
        self.assertEqual(classificar_thi(88.9), "moderado")

    def test_estresse_severo(self):
        self.assertEqual(classificar_thi(89.0), "severo")
        self.assertEqual(classificar_thi(95.0), "severo")

    def test_sem_leitura(self):
        self.assertEqual(classificar_thi(None), "sem_dados")


class SerieDiariaTests(SimpleTestCase):
    HOJE = date(2026, 10, 20)

    def test_cobre_os_ultimos_dias_do_mais_antigo_ao_de_hoje(self):
        serie = serie_diaria({}, self.HOJE, dias=7)
        self.assertEqual(len(serie), 7)
        self.assertEqual(serie[0]["data"], date(2026, 10, 14))
        self.assertEqual(serie[-1]["data"], self.HOJE)

    def test_dia_sem_ordenha_fica_sem_valor(self):
        serie = serie_diaria({date(2026, 10, 19): 100.0}, self.HOJE, dias=3)
        self.assertEqual([d["litros"] for d in serie], [None, 100.0, None])

    def test_producao_zero_e_diferente_de_sem_registro(self):
        serie = serie_diaria({date(2026, 10, 19): 0.0, date(2026, 10, 20): 50.0}, self.HOJE, dias=3)
        self.assertEqual([d["litros"] for d in serie], [None, 0.0, 50.0])

    def test_altura_e_proporcional_ao_maior_dia(self):
        serie = serie_diaria({date(2026, 10, 19): 100.0, date(2026, 10, 20): 50.0}, self.HOJE, dias=2)
        self.assertEqual([d["pct"] for d in serie], [100.0, 50.0])

    def test_dados_fora_da_janela_sao_ignorados(self):
        serie = serie_diaria({date(2026, 10, 1): 900.0, date(2026, 10, 20): 40.0}, self.HOJE, dias=3)
        self.assertEqual(serie[-1]["pct"], 100.0)

    def test_sem_nenhum_dado_nao_divide_por_zero(self):
        serie = serie_diaria({}, self.HOJE, dias=3)
        self.assertEqual([d["pct"] for d in serie], [0, 0, 0])


class ExportacaoPdfTests(SimpleTestCase):
    """Gera os PDFs a partir de contextos fictícios (sem banco)."""

    def _ctx_umidade(self, linhas):
        resumo = {
            "total_sensores": len(linhas), "media": 70.0, "minima": 52.0, "maxima": 86.0,
            "situacao_media": "ideal", "situacao_media_label": "Ideal", "fora_da_faixa": 2,
            "sem_leitura": 0, "alertas_qtd": 3, "alertas_maior": 86.0,
            "producao_qtd": 10, "producao_total": 150.0, "producao_media": 15.0,
        }
        return {"linhas": linhas, "resumo": resumo, "filtro_situacao": "",
                "umidade_min": 60.0, "umidade_max": 80.0}

    def test_pdf_de_umidade_e_valido(self):
        from types import SimpleNamespace

        from . import exportacao
        from .pdf import gerar_pdf

        linhas = [
            {"sensor": SimpleNamespace(__str__=lambda s: "Sensor #1"), "umidade": 86.0,
             "situacao": "alta", "situacao_label": "Umidade alta"},
            {"sensor": "Sensor #2 <b>&</b>", "umidade": None,
             "situacao": "sem_dados", "situacao_label": "Sem leitura"},
        ]
        pdf = gerar_pdf(exportacao.umidade(self._ctx_umidade(linhas)))
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_pdf_sem_linhas_nao_quebra(self):
        from . import exportacao
        from .pdf import gerar_pdf

        pdf = gerar_pdf(exportacao.umidade(self._ctx_umidade([])))
        self.assertTrue(pdf.startswith(b"%PDF"))

    def _ctx_thi(self, linhas, media=82.0, situacao_media="moderado"):
        resumo = {
            "total_sensores": len(linhas), "media": media, "minima": 70.4, "maxima": 90.1,
            "situacao_media": situacao_media, "situacao_media_label": "Estresse moderado",
            "temperatura_media": 27.5, "umidade_media": 68.0, "em_estresse": 2, "sem_leitura": 1,
            "producao_qtd": 10, "producao_total": 150.0, "producao_media": 15.0,
        }
        return {"linhas": linhas, "resumo": resumo, "filtro_situacao": "",
                "thi_leve": 72.0, "thi_moderado": 79.0, "thi_severo": 89.0}

    def test_pdf_de_thi_e_valido(self):
        from . import exportacao
        from .pdf import gerar_pdf

        linhas = [
            {"sensor": "Sensor #1", "temperatura": 31.0, "umidade": 88.0, "thi": 86.5,
             "situacao": "moderado", "situacao_label": "Estresse moderado"},
            {"sensor": "Sensor #2", "temperatura": None, "umidade": 70.0, "thi": None,
             "situacao": "sem_dados", "situacao_label": "Sem leitura"},
        ]
        pdf = gerar_pdf(exportacao.thi(self._ctx_thi(linhas)))
        self.assertTrue(pdf.startswith(b"%PDF"))

    def test_pdf_de_thi_sem_leituras_nao_quebra(self):
        from . import exportacao
        from .pdf import gerar_pdf

        ctx = self._ctx_thi([], media=None, situacao_media="sem_dados")
        ctx["resumo"].update(minima=None, maxima=None, temperatura_media=None, umidade_media=None,
                             producao_media=None)
        pdf = gerar_pdf(exportacao.thi(ctx))
        self.assertTrue(pdf.startswith(b"%PDF"))
