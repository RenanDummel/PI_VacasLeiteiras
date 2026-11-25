import time
import uuid
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from contas.supabase_auth import SupabaseAuthError

EU = "11111111-1111-1111-1111-111111111111"
ANA = "22222222-2222-2222-2222-222222222222"
BIA = "33333333-3333-3333-3333-333333333333"
ANA_UUID = uuid.UUID(ANA)   # o conversor <uuid:...> entrega UUID às views


def conta(user_id, email, nome, cargo="operador"):
    """Conta no formato da API de admin do Supabase."""
    return {
        "id": user_id, "email": email, "created_at": "2026-01-10T12:00:00Z",
        "last_sign_in_at": "2026-11-20T09:30:00Z",
        "user_metadata": {"nome": nome}, "app_metadata": {"cargo": cargo},
    }


CONTAS = [
    conta(EU, "eu@fazenda.com", "Eu Mesmo", "administrador"),
    conta(ANA, "ana@fazenda.com", "Ana Souza"),
    conta(BIA, "bia@fazenda.com", "Bia Lima", "administrador"),
]

VIEWS = "usuarios.views.supabase_auth"


@override_settings(
    SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies",
    SUPABASE_URL="https://proj.supabase.co",
    SUPABASE_ANON_KEY="anon",
    SUPABASE_SERVICE_ROLE_KEY="service",
)
class UsuariosBase(SimpleTestCase):
    cargo_na_sessao = "administrador"
    cargo_no_supabase = "administrador"

    def setUp(self):
        sessao = self.client.session
        sessao.update({
            "sb_access_token": "tok", "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": EU, "sb_email": "eu@fazenda.com", "sb_nome": "Eu Mesmo",
            "sb_cargo": self.cargo_na_sessao,
        })
        sessao.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key

        # O decorator confere o cargo no Supabase a cada chamada.
        patcher = mock.patch(
            "contas.decorators.supabase_auth.get_user",
            return_value={"app_metadata": {"cargo": self.cargo_no_supabase}},
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def _mensagens(self, resposta):
        """Mensagens exibidas após o redirect (a tela de destino é aberta com o Supabase simulado)."""
        with mock.patch(f"{VIEWS}.list_users", return_value=CONTAS), \
                mock.patch(f"{VIEWS}.get_user_admin", side_effect=lambda uid: next(c for c in CONTAS if c["id"] == str(uid))):
            seguida = self.client.get(resposta.url) if resposta.status_code == 302 else resposta
        return [str(m) for m in seguida.context["messages"]]


class AcessoTests(UsuariosBase):
    cargo_no_supabase = "operador"
    cargo_na_sessao = "operador"

    def test_operador_nao_acessa_nenhuma_rota(self):
        rotas = [
            ("get", "index", []), ("post", "criar", []),
            ("get", "editar", [ANA]), ("post", "salvar", [ANA]),
            ("post", "redefinir_senha", [ANA]), ("post", "excluir", [ANA]),
        ]
        with mock.patch(f"{VIEWS}.create_user") as criar, mock.patch(f"{VIEWS}.update_user_admin") as atualizar, \
                mock.patch(f"{VIEWS}.delete_user") as excluir:
            for metodo, nome, args in rotas:
                with self.subTest(rota=nome):
                    resposta = getattr(self.client, metodo)(reverse(f"usuarios:{nome}", args=args))
                    self.assertEqual(resposta.status_code, 403)
            for fake in (criar, atualizar, excluir):
                fake.assert_not_called()

    def test_menu_oculto_para_operador(self):
        # A tela de Configurações não consulta o banco, então serve para ver a barra lateral.
        tela = self.client.get(reverse("configuracoes:index"))
        self.assertNotContains(tela, reverse("usuarios:index"))

    def test_menu_aparece_para_administrador(self):
        sessao = self.client.session
        sessao["sb_cargo"] = "administrador"
        sessao.save()
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key
        tela = self.client.get(reverse("configuracoes:index"))
        self.assertContains(tela, reverse("usuarios:index"))


class AcessoAnonimoTests(UsuariosBase):
    def test_sem_login_vai_para_a_tela_de_acesso(self):
        self.client.cookies.clear()
        resposta = self.client.get(reverse("usuarios:index"))
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/?next=", resposta.url)


class ListaTests(UsuariosBase):
    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS)
    def test_lista_os_outros_e_nunca_o_proprio_usuario(self, _):
        tela = self.client.get(reverse("usuarios:index"))

        self.assertContains(tela, "ana@fazenda.com")
        self.assertContains(tela, "bia@fazenda.com")
        # O e-mail do administrador aparece no rodapé da barra lateral; na tabela, nunca.
        tabela = tela.content.decode().split("Usuários cadastrados")[1]
        self.assertNotIn("eu@fazenda.com", tabela)
        self.assertNotContains(tela, reverse("usuarios:editar", args=[EU]))
        self.assertContains(tela, reverse("usuarios:editar", args=[ANA]))

    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS + [conta("44444444-4444-4444-4444-444444444444", "caio@fazenda.com", "Caio")])
    def test_resumo_conta_so_os_outros_usuarios(self, _):
        tela = self.client.get(reverse("usuarios:index"))
        # CONTAS tem eu (admin), Ana (operador) e Bia (admin); mais Caio (operador). Sem mim: 3.
        self.assertEqual(tela.context["resumo"], {
            "total": 3, "administradores": 1, "operadores": 2, "nunca_entraram": 0,
        })
        self.assertContains(tela, "AS")   # iniciais de Ana Souza no avatar

    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS)
    def test_formulario_de_novo_usuario_comeca_recolhido(self, _):
        html = self.client.get(reverse("usuarios:index")).content.decode()
        self.assertIn('<details class="panel panel--compact disclosure" >', html)

    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS)
    @mock.patch(f"{VIEWS}.create_user")
    def test_formulario_reabre_quando_a_criacao_da_erro(self, criar, _):
        resposta = self.client.post(reverse("usuarios:criar"), {
            "nome": "Carla", "email": "carla@fazenda.com", "senha": "123", "cargo": "operador",
        })
        self.assertIn('disclosure" open>', resposta.content.decode())

    @mock.patch(f"{VIEWS}.list_users", return_value=[CONTAS[0]])
    def test_lista_vazia(self, _):
        self.assertContains(self.client.get(reverse("usuarios:index")), "Nenhum outro usuário cadastrado.")

    @mock.patch(f"{VIEWS}.list_users", side_effect=SupabaseAuthError("Falha ao listar."))
    def test_erro_do_supabase_vira_mensagem(self, _):
        tela = self.client.get(reverse("usuarios:index"))
        self.assertEqual(tela.status_code, 200)
        self.assertContains(tela, "Falha ao listar.")

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="")
    @mock.patch(f"{VIEWS}.list_users")
    def test_sem_chave_de_servico_mostra_nao_habilitado(self, listar):
        tela = self.client.get(reverse("usuarios:index"))
        self.assertContains(tela, "Gestão de usuários não habilitada.")
        self.assertNotContains(tela, "SUPABASE_SERVICE_ROLE_KEY")
        self.assertNotContains(tela, "Novo usuário")
        listar.assert_not_called()


class ProprioUsuarioTests(UsuariosBase):
    """O administrador logado não pode ser gerenciado por aqui — nem forçando a URL."""

    def test_nenhuma_acao_aceita_a_propria_conta(self):
        acoes = [
            ("get", "editar", {}), ("post", "salvar", {"nome": "X", "email": "x@x.com", "cargo": "operador"}),
            ("post", "redefinir_senha", {"nova_senha": "Cavalo-Azul-42", "confirmar_senha": "Cavalo-Azul-42"}),
            ("post", "excluir", {"confirmo": "on"}),
        ]
        with mock.patch(f"{VIEWS}.update_user_admin") as atualizar, mock.patch(f"{VIEWS}.delete_user") as excluir, \
                mock.patch(f"{VIEWS}.get_user_admin") as buscar:
            for metodo, nome, dados in acoes:
                with self.subTest(acao=nome):
                    url = reverse(f"usuarios:{nome}", args=[EU])
                    resposta = self.client.post(url, dados) if metodo == "post" else self.client.get(url)
                    self.assertRedirects(resposta, reverse("usuarios:index"), fetch_redirect_response=False)
                    self.assertIn("própria conta", self._mensagens(resposta)[0])
            atualizar.assert_not_called()
            excluir.assert_not_called()
            buscar.assert_not_called()

    def test_comparacao_ignora_maiusculas_no_id(self):
        with mock.patch(f"{VIEWS}.delete_user") as excluir:
            resposta = self.client.post(reverse("usuarios:excluir", args=[EU.upper()]), {"confirmo": "on"})
        self.assertEqual(resposta.status_code, 302)
        excluir.assert_not_called()


class CriarTests(UsuariosBase):
    DADOS = {"nome": "Carla Dias", "email": "carla@fazenda.com", "senha": "Cavalo-Azul-42", "cargo": "operador"}

    @mock.patch(f"{VIEWS}.create_user")
    def test_cria_o_usuario(self, criar):
        resposta = self.client.post(reverse("usuarios:criar"), self.DADOS)

        criar.assert_called_once_with("carla@fazenda.com", "Cavalo-Azul-42", nome="Carla Dias", cargo="operador")
        self.assertIn("Carla Dias criado", self._mensagens(resposta)[0])

    @mock.patch(f"{VIEWS}.create_user")
    def test_cria_administrador(self, criar):
        self.client.post(reverse("usuarios:criar"), {**self.DADOS, "cargo": "administrador"})
        self.assertEqual(criar.call_args.kwargs["cargo"], "administrador")

    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS)
    @mock.patch(f"{VIEWS}.create_user")
    def test_senha_fraca_nao_chega_ao_supabase_e_preserva_o_digitado(self, criar, _):
        resposta = self.client.post(reverse("usuarios:criar"), {**self.DADOS, "senha": "123456"})

        criar.assert_not_called()
        self.assertEqual(resposta.status_code, 200)
        textos = [str(m) for m in resposta.context["messages"]]
        self.assertTrue(any("8 caracteres" in t for t in textos))
        self.assertContains(resposta, 'value="carla@fazenda.com"')
        self.assertNotContains(resposta, "123456")

    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS)
    @mock.patch(f"{VIEWS}.create_user")
    def test_campos_e_cargo_invalidos(self, criar, _):
        for dados, trecho in (
            ({"nome": "", "email": ""}, "Preencha nome e e-mail"),
            ({"cargo": "dono"}, "cargo válido"),
        ):
            with self.subTest(dados=dados):
                resposta = self.client.post(reverse("usuarios:criar"), {**self.DADOS, **dados})
                self.assertTrue(any(trecho in str(m) for m in resposta.context["messages"]))
        criar.assert_not_called()

    @mock.patch(f"{VIEWS}.list_users", return_value=CONTAS)
    @mock.patch(f"{VIEWS}.create_user", side_effect=SupabaseAuthError("Já existe uma conta com este e-mail."))
    def test_email_ja_cadastrado(self, criar, _):
        resposta = self.client.post(reverse("usuarios:criar"), self.DADOS)
        self.assertContains(resposta, "Já existe uma conta com este e-mail.")

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="")
    @mock.patch(f"{VIEWS}.create_user")
    def test_desabilitado(self, criar):
        resposta = self.client.post(reverse("usuarios:criar"), self.DADOS)
        criar.assert_not_called()
        self.assertEqual(self._mensagens(resposta), ["Gestão de usuários não habilitada."])


class SalvarTests(UsuariosBase):
    def _alvo(self):
        return mock.patch(f"{VIEWS}.get_user_admin", return_value=conta(ANA, "ana@fazenda.com", "Ana Souza"))

    def test_envia_so_o_que_mudou(self):
        with self._alvo(), mock.patch(f"{VIEWS}.update_user_admin") as atualizar:
            resposta = self.client.post(reverse("usuarios:salvar", args=[ANA]), {
                "nome": "Ana Souza", "email": "ana@fazenda.com", "cargo": "administrador",
            })
        atualizar.assert_called_once_with(ANA_UUID, cargo="administrador")
        self.assertRedirects(resposta, reverse("usuarios:editar", args=[ANA]), fetch_redirect_response=False)

    def test_troca_nome_e_email(self):
        with self._alvo(), mock.patch(f"{VIEWS}.update_user_admin") as atualizar:
            self.client.post(reverse("usuarios:salvar", args=[ANA]), {
                "nome": "Ana Souza Lima", "email": "ana.lima@fazenda.com", "cargo": "operador",
            })
        atualizar.assert_called_once_with(ANA_UUID, nome="Ana Souza Lima", email="ana.lima@fazenda.com")

    def test_sem_alteracao_nao_chama_o_supabase(self):
        with self._alvo(), mock.patch(f"{VIEWS}.update_user_admin") as atualizar:
            resposta = self.client.post(reverse("usuarios:salvar", args=[ANA]), {
                "nome": "Ana Souza", "email": "ANA@fazenda.com", "cargo": "operador",
            })
        atualizar.assert_not_called()
        self.assertEqual(self._mensagens(resposta), ["Nenhuma alteração para salvar."])

    def test_dados_invalidos(self):
        with self._alvo(), mock.patch(f"{VIEWS}.update_user_admin") as atualizar:
            for dados, trecho in (
                ({"nome": "", "email": "ana@fazenda.com", "cargo": "operador"}, "Preencha nome e e-mail"),
                ({"nome": "Ana", "email": "ana@fazenda.com", "cargo": "root"}, "cargo válido"),
            ):
                with self.subTest(dados=dados):
                    resposta = self.client.post(reverse("usuarios:salvar", args=[ANA]), dados)
                    self.assertEqual(resposta.status_code, 200)
                    self.assertTrue(any(trecho in str(m) for m in resposta.context["messages"]))
            atualizar.assert_not_called()

    def test_usuario_inexistente_volta_para_a_lista(self):
        with mock.patch(f"{VIEWS}.get_user_admin", side_effect=SupabaseAuthError("Usuário não encontrado.", status_code=404)), \
                mock.patch(f"{VIEWS}.update_user_admin") as atualizar:
            resposta = self.client.post(reverse("usuarios:salvar", args=[ANA]), {
                "nome": "A", "email": "a@a.com", "cargo": "operador",
            })
        atualizar.assert_not_called()
        self.assertRedirects(resposta, reverse("usuarios:index"), fetch_redirect_response=False)

    def test_tela_de_edicao_traz_os_dados_atuais(self):
        with self._alvo():
            tela = self.client.get(reverse("usuarios:editar", args=[ANA]))
        self.assertContains(tela, 'value="Ana Souza"')
        self.assertContains(tela, 'value="ana@fazenda.com"')


class SenhaTests(UsuariosBase):
    def _post(self, nova, confirmar=None):
        with mock.patch(f"{VIEWS}.get_user_admin", return_value=conta(ANA, "ana@fazenda.com", "Ana Souza")), \
                mock.patch(f"{VIEWS}.update_user_admin") as atualizar:
            resposta = self.client.post(reverse("usuarios:redefinir_senha", args=[ANA]), {
                "nova_senha": nova, "confirmar_senha": nova if confirmar is None else confirmar,
            })
        return resposta, atualizar

    def test_redefine_com_senha_forte(self):
        resposta, atualizar = self._post("Cavalo-Azul-42")
        atualizar.assert_called_once_with(ANA_UUID, password="Cavalo-Azul-42")
        self.assertIn("redefinida", self._mensagens(resposta)[0])

    def test_aplica_as_mesmas_regras_de_senha(self):
        for senha in ("abc123", "somenteletras", "password1", "ana12345678"):
            with self.subTest(senha=senha):
                _, atualizar = self._post(senha)
                atualizar.assert_not_called()

    def test_confirmacao_diferente(self):
        resposta, atualizar = self._post("Cavalo-Azul-42", "Outra-Senha-9")
        atualizar.assert_not_called()
        self.assertIn("não é igual", self._mensagens(resposta)[0])


class ExcluirTests(UsuariosBase):
    def _post(self, dados):
        with mock.patch(f"{VIEWS}.get_user_admin", return_value=conta(ANA, "ana@fazenda.com", "Ana Souza")), \
                mock.patch(f"{VIEWS}.delete_user") as excluir:
            resposta = self.client.post(reverse("usuarios:excluir", args=[ANA]), dados)
        return resposta, excluir

    def test_exclui_com_confirmacao(self):
        resposta, excluir = self._post({"confirmo": "on"})
        excluir.assert_called_once_with(ANA_UUID)
        self.assertRedirects(resposta, reverse("usuarios:index"), fetch_redirect_response=False)
        self.assertIn("Ana Souza excluído", self._mensagens(resposta)[0])

    def test_sem_confirmar_nao_exclui(self):
        resposta, excluir = self._post({})
        excluir.assert_not_called()
        self.assertIn("confirmação", self._mensagens(resposta)[0])

    def test_so_aceita_post(self):
        self.assertEqual(self.client.get(reverse("usuarios:excluir", args=[ANA])).status_code, 405)

    def test_erro_do_supabase_nao_perde_a_conta_na_tela(self):
        with mock.patch(f"{VIEWS}.get_user_admin", return_value=conta(ANA, "ana@fazenda.com", "Ana Souza")), \
                mock.patch(f"{VIEWS}.delete_user", side_effect=SupabaseAuthError("Falhou.")):
            resposta = self.client.post(reverse("usuarios:excluir", args=[ANA]), {"confirmo": "on"})
        self.assertRedirects(resposta, reverse("usuarios:editar", args=[ANA]), fetch_redirect_response=False)


class CadastroRemovidoTests(UsuariosBase):
    def test_rota_de_cadastro_nao_existe_mais(self):
        self.assertEqual(self.client.get("/cadastro/").status_code, 404)

    def test_login_nao_tem_link_de_cadastro(self):
        self.client.cookies.clear()
        tela = self.client.get("/")
        self.assertEqual(tela.status_code, 200)
        self.assertNotContains(tela, "Cadastre-se")
        self.assertNotContains(tela, "/cadastro/")


class JanelaDeExclusaoTests(UsuariosBase):
    def test_exclusao_usa_janela_de_confirmacao_e_nao_checkbox(self):
        with mock.patch(f"{VIEWS}.get_user_admin", return_value=conta(ANA, "ana@fazenda.com", "Ana Souza")):
            tela = self.client.get(reverse("usuarios:editar", args=[ANA]))

        self.assertContains(tela, "<dialog")
        self.assertContains(tela, 'data-abrir-dialogo="dialogo-excluir"')
        self.assertContains(tela, "Excluir Ana Souza?")
        self.assertContains(tela, 'name="confirmo" value="on"')
        self.assertContains(tela, "dialogo.js")
        self.assertNotContains(tela, 'type="checkbox"')
        self.assertNotContains(tela, "Entendo que a exclusão")
