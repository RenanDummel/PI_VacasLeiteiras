import time
from unittest import mock

from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from contas.supabase_auth import SupabaseAuthError

# Sessões em cookie assinado: os testes não precisam de banco (nem do Supabase).
COOKIE_SESSION = override_settings(
    SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies",
)


@COOKIE_SESSION
class ConfiguracoesTests(SimpleTestCase):
    def setUp(self):
        sessao = self.client.session
        sessao.update({
            "sb_access_token": "token-abc",
            "sb_refresh_token": "refresh",
            "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": "uid-1",
            "sb_email": "maria@fazenda.com",
            "sb_nome": "Maria",
            "sb_cargo": "operador",
        })
        sessao.save()
        # Em cookie assinado o "id" da sessão é o próprio conteúdo e muda a cada save():
        # o cliente de teste só grava o cookie na criação, então regravamos aqui.
        self.client.cookies[settings.SESSION_COOKIE_NAME] = sessao.session_key

    def _mensagens(self, resposta):
        return [str(m) for m in resposta.context["messages"]]

    def _seguir(self, resposta):
        """Segue o redirect de volta para a tela e devolve as mensagens exibidas."""
        self.assertEqual(resposta.status_code, 302)
        return self._mensagens(self.client.get(resposta.url))

    # --- acesso -------------------------------------------------------------

    def test_exige_login(self):
        self.client.cookies.clear()
        for nome in ("index", "salvar_perfil", "alterar_senha", "excluir_conta"):
            resposta = self.client.get(reverse(f"configuracoes:{nome}"))
            self.assertEqual(resposta.status_code, 302)
            self.assertIn("/?next=", resposta.url)

    def test_tela_mostra_os_dados_atuais(self):
        resposta = self.client.get(reverse("configuracoes:index"))
        self.assertContains(resposta, 'value="Maria"')
        self.assertContains(resposta, 'value="maria@fazenda.com"')

    def test_acoes_so_aceitam_post(self):
        for nome in ("salvar_perfil", "alterar_senha", "excluir_conta"):
            self.assertEqual(self.client.get(reverse(f"configuracoes:{nome}")).status_code, 405)

    # --- dados da conta -----------------------------------------------------

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    def test_trocar_so_o_nome_nao_pede_senha(self, update_user):
        update_user.return_value = {"email": "maria@fazenda.com", "user_metadata": {"nome": "Maria Silva"}}

        resposta = self.client.post(reverse("configuracoes:salvar_perfil"), {
            "nome": "Maria Silva", "email": "maria@fazenda.com",
        })

        update_user.assert_called_once_with(
            "token-abc", email=None, data={"nome": "Maria Silva"},
        )
        self.assertEqual(self._seguir(resposta), ["Dados da conta atualizados."])
        self.assertEqual(self.client.session["sb_nome"], "Maria Silva")

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_trocar_email_exige_senha_correta(self, sign_in, update_user):
        sign_in.side_effect = SupabaseAuthError("E-mail ou senha inválidos.", status_code=400)

        resposta = self.client.post(reverse("configuracoes:salvar_perfil"), {
            "nome": "Maria", "email": "nova@fazenda.com", "senha_atual": "errada",
        })

        update_user.assert_not_called()
        self.assertEqual(resposta.status_code, 200)
        self.assertIn("Senha atual incorreta.", self._mensagens(resposta))
        # O que foi digitado volta para o formulário.
        self.assertContains(resposta, 'value="nova@fazenda.com"')

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_trocar_email_pendente_de_confirmacao(self, sign_in, update_user):
        # O Supabase só troca `email` depois do clique no link; até lá devolve o antigo.
        update_user.return_value = {
            "email": "maria@fazenda.com", "new_email": "nova@fazenda.com",
            "user_metadata": {"nome": "Maria"},
        }

        resposta = self.client.post(reverse("configuracoes:salvar_perfil"), {
            "nome": "Maria", "email": "nova@fazenda.com", "senha_atual": "segredo",
        })

        update_user.assert_called_once()
        mensagens = self._seguir(resposta)
        self.assertIn("link de confirmação", mensagens[0])
        self.assertEqual(self.client.session["sb_email"], "maria@fazenda.com")

    def test_nome_ou_email_vazio_e_recusado(self):
        resposta = self.client.post(reverse("configuracoes:salvar_perfil"), {"nome": " ", "email": ""})
        self.assertIn("Preencha nome e e-mail.", self._mensagens(resposta))

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    def test_sem_alteracao_nao_chama_o_supabase(self, update_user):
        resposta = self.client.post(reverse("configuracoes:salvar_perfil"), {
            "nome": "Maria", "email": "MARIA@fazenda.com",
        })
        update_user.assert_not_called()
        self.assertEqual(self._seguir(resposta), ["Nenhuma alteração para salvar."])

    # --- senha --------------------------------------------------------------

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_alterar_senha(self, sign_in, update_user):
        resposta = self.client.post(reverse("configuracoes:alterar_senha"), {
            "senha_atual": "antiga", "nova_senha": "novinha1", "confirmar_senha": "novinha1",
        })
        sign_in.assert_called_once_with("maria@fazenda.com", "antiga")
        update_user.assert_called_once_with("token-abc", password="novinha1")
        self.assertEqual(self._seguir(resposta), ["Senha alterada com sucesso."])

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_senha_nova_invalida_nao_chama_o_supabase(self, sign_in, update_user):
        casos = [
            ({"nova_senha": "abc123", "confirmar_senha": "abc123"}, "pelo menos 8 caracteres"),
            ({"nova_senha": "somenteletras", "confirmar_senha": "somenteletras"}, "letras e números"),
            ({"nova_senha": "maria12345", "confirmar_senha": "maria12345"}, "seu nome ou e-mail"),
            ({"nova_senha": "novinha1", "confirmar_senha": "outra123"}, "não é igual"),
        ]
        for campos, trecho in casos:
            with self.subTest(campos=campos):
                resposta = self.client.post(
                    reverse("configuracoes:alterar_senha"), {"senha_atual": "antiga", **campos},
                )
                self.assertIn(trecho, self._seguir(resposta)[0])
        sign_in.assert_not_called()
        update_user.assert_not_called()

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_nova_senha_igual_a_atual(self, sign_in, update_user):
        resposta = self.client.post(reverse("configuracoes:alterar_senha"), {
            "senha_atual": "novinha1", "nova_senha": "novinha1", "confirmar_senha": "novinha1",
        })
        update_user.assert_not_called()
        self.assertIn("diferente da atual", self._seguir(resposta)[0])

    @mock.patch("configuracoes.views.supabase_auth.update_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_senha_atual_errada(self, sign_in, update_user):
        sign_in.side_effect = SupabaseAuthError("E-mail ou senha inválidos.", status_code=400)
        resposta = self.client.post(reverse("configuracoes:alterar_senha"), {
            "senha_atual": "errada", "nova_senha": "novinha1", "confirmar_senha": "novinha1",
        })
        update_user.assert_not_called()
        self.assertEqual(self._seguir(resposta), ["Senha atual incorreta."])

    # --- exclusão -----------------------------------------------------------

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="chave-secreta")
    @mock.patch("configuracoes.views.supabase_auth.delete_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_excluir_conta_encerra_a_sessao(self, sign_in, delete_user):
        resposta = self.client.post(reverse("configuracoes:excluir_conta"), {
            "senha_atual": "segredo", "confirmo": "on",
        })
        delete_user.assert_called_once_with("uid-1")
        self.assertRedirects(resposta, reverse("contas:login"), fetch_redirect_response=False)
        self.assertNotIn("sb_access_token", self.client.session)

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="chave-secreta")
    @mock.patch("configuracoes.views.supabase_auth.delete_user")
    @mock.patch("configuracoes.views.supabase_auth.sign_in")
    def test_excluir_conta_sem_confirmar_ou_com_senha_errada(self, sign_in, delete_user):
        self.client.post(reverse("configuracoes:excluir_conta"), {"senha_atual": "segredo"})

        sign_in.side_effect = SupabaseAuthError("E-mail ou senha inválidos.", status_code=400)
        self.client.post(reverse("configuracoes:excluir_conta"), {"senha_atual": "errada", "confirmo": "on"})

        delete_user.assert_not_called()
        self.assertIn("sb_access_token", self.client.session)

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="")
    @mock.patch("configuracoes.views.supabase_auth.delete_user")
    def test_excluir_conta_desativado_sem_chave_de_servico(self, delete_user):
        tela = self.client.get(reverse("configuracoes:index"), {"secao": "excluir"})
        self.assertContains(tela, "Exclusão não habilitada.")
        self.assertNotContains(tela, "SUPABASE_SERVICE_ROLE_KEY")
        self.assertNotContains(tela, "Excluir minha conta")

        resposta = self.client.post(reverse("configuracoes:excluir_conta"), {
            "senha_atual": "segredo", "confirmo": "on",
        })
        delete_user.assert_not_called()
        self.assertEqual(self._seguir(resposta), ["Exclusão não habilitada."])
        self.assertIn("sb_access_token", self.client.session)

    # --- cabeçalho do perfil e navegação -------------------------------------

    def test_cabecalho_com_iniciais_nome_e_cargo(self):
        # Avatar, nome, e-mail e cargo de quem está logado.
        tela = self.client.get(reverse("configuracoes:index"))
        self.assertContains(tela, 'class="avatar avatar--lg"')
        self.assertContains(tela, ">MA<")                      # Maria -> duas primeiras letras
        self.assertContains(tela, "maria@fazenda.com")
        self.assertContains(tela, "Operador")

    # --- um cartão por vez ----------------------------------------------------

    SECOES = {"dados": "Dados pessoais", "senha": "Alterar senha", "excluir": "Excluir conta"}

    def test_mostra_so_o_cartao_selecionado(self):
        for secao, titulo in self.SECOES.items():
            with self.subTest(secao=secao):
                tela = self.client.get(reverse("configuracoes:index"), {"secao": secao})
                html = tela.content.decode()
                self.assertIn(f'id="titulo-{secao}"', html)
                for outra in set(self.SECOES) - {secao}:
                    self.assertNotIn(f'id="titulo-{outra}"', html)
                # A navegação lateral continua inteira e marca a seção aberta.
                for nome in self.SECOES:
                    self.assertContains(tela, f"?secao={nome}")
                self.assertContains(tela, 'aria-current="page"', count=1)

    def test_sem_secao_ou_secao_invalida_abre_dados_pessoais(self):
        for query in ({}, {"secao": "xyz"}, {"secao": ""}):
            with self.subTest(query=query):
                html = self.client.get(reverse("configuracoes:index"), query).content.decode()
                self.assertIn('id="titulo-dados"', html)
                self.assertNotIn('id="titulo-senha"', html)

    def test_acoes_voltam_para_o_cartao_em_que_estavam(self):
        with mock.patch("configuracoes.views.supabase_auth.sign_in", side_effect=SupabaseAuthError("x", status_code=400)):
            resposta = self.client.post(reverse("configuracoes:alterar_senha"), {
                "senha_atual": "errada", "nova_senha": "novinha1", "confirmar_senha": "novinha1",
            })
        self.assertRedirects(resposta, reverse("configuracoes:index") + "?secao=senha", fetch_redirect_response=False)

        resposta = self.client.post(reverse("configuracoes:salvar_perfil"), {"nome": "Maria", "email": "maria@fazenda.com"})
        self.assertRedirects(resposta, reverse("configuracoes:index") + "?secao=dados", fetch_redirect_response=False)

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="chave-secreta")
    def test_exclusao_usa_janela_de_confirmacao_e_nao_checkbox(self):
        tela = self.client.get(reverse("configuracoes:index"), {"secao": "excluir"})

        self.assertContains(tela, "<dialog")
        self.assertContains(tela, 'data-abrir-dialogo="dialogo-excluir"')
        self.assertContains(tela, 'name="confirmo" value="on"')     # o que o servidor exige
        self.assertContains(tela, "dialogo.js")
        self.assertNotContains(tela, 'type="checkbox"')
        self.assertNotContains(tela, "Entendo que a exclusão")

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="chave-secreta")
    @mock.patch("configuracoes.views.supabase_auth.delete_user")
    def test_post_direto_sem_confirmo_nao_exclui(self, delete_user):
        resposta = self.client.post(reverse("configuracoes:excluir_conta"), {"senha_atual": "segredo"})
        delete_user.assert_not_called()
        self.assertRedirects(resposta, reverse("configuracoes:index") + "?secao=excluir", fetch_redirect_response=False)
