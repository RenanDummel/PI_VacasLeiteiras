import time
from io import StringIO
from unittest import mock

from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase, override_settings

from . import decorators, permissoes, senhas, session, supabase_auth

CONFIG = override_settings(
    SUPABASE_URL="https://proj.supabase.co",
    SUPABASE_ANON_KEY="anon-key",
    SUPABASE_SERVICE_ROLE_KEY="service-key",
)


def _resposta(status=200, corpo=b"{}", json=None):
    r = mock.Mock(status_code=status, content=corpo)
    r.json.return_value = json if json is not None else {}
    return r


@CONFIG
class UpdateUserTests(SimpleTestCase):
    @mock.patch("contas.supabase_auth.requests.request")
    def test_usa_o_token_do_usuario_e_a_chave_anon(self, request):
        request.return_value = _resposta(json={"id": "u1"})

        supabase_auth.update_user("tok", email="a@b.com", data={"nome": "A"})

        (metodo, url), kwargs = request.call_args
        self.assertEqual((metodo, url), ("PUT", "https://proj.supabase.co/auth/v1/user"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer tok")
        self.assertEqual(kwargs["headers"]["apikey"], "anon-key")
        self.assertEqual(kwargs["json"], {"email": "a@b.com", "data": {"nome": "A"}})

    @mock.patch("contas.supabase_auth.requests.request")
    def test_so_envia_o_que_foi_informado(self, request):
        request.return_value = _resposta()
        supabase_auth.update_user("tok", password="nova123")
        self.assertEqual(request.call_args.kwargs["json"], {"password": "nova123"})

    @mock.patch("contas.supabase_auth.requests.request")
    def test_traduz_erro_de_senha_repetida(self, request):
        request.return_value = _resposta(
            status=422,
            corpo=b"x",
            json={"msg": "New password should be different from the old password."},
        )
        with self.assertRaises(supabase_auth.SupabaseAuthError) as ctx:
            supabase_auth.update_user("tok", password="igual")
        self.assertEqual(ctx.exception.friendly_message, "A nova senha deve ser diferente da atual.")


@CONFIG
class DeleteUserTests(SimpleTestCase):
    @mock.patch("contas.supabase_auth.requests.request")
    def test_usa_a_chave_de_servico_na_rota_admin(self, request):
        request.return_value = _resposta()

        supabase_auth.delete_user("uid-9")

        (metodo, url), kwargs = request.call_args
        self.assertEqual((metodo, url), ("DELETE", "https://proj.supabase.co/auth/v1/admin/users/uid-9"))
        self.assertEqual(kwargs["headers"]["apikey"], "service-key")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer service-key")

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="")
    @mock.patch("contas.supabase_auth.requests.request")
    def test_sem_chave_de_servico_nao_chama_o_supabase(self, request):
        with self.assertRaises(supabase_auth.SupabaseAuthError):
            supabase_auth.delete_user("uid-9")
        request.assert_not_called()

    @mock.patch("contas.supabase_auth.requests.request")
    def test_a_chave_de_servico_nao_vaza_para_as_outras_chamadas(self, request):
        request.return_value = _resposta(json={"access_token": "t"})
        supabase_auth.sign_in("a@b.com", "senha")
        self.assertEqual(request.call_args.kwargs["headers"]["apikey"], "anon-key")


class SenhasTests(SimpleTestCase):
    def erros(self, senha, nome="Maria Silva", email="maria@fazenda.com"):
        return senhas.validar_nova_senha(senha, nome=nome, email=email)

    def test_senha_forte_e_aceita(self):
        self.assertEqual(self.erros("Cavalo-Azul-42"), [])

    def test_minimo_de_8_caracteres(self):
        self.assertTrue(any("8 caracteres" in e for e in self.erros("Ab1")))
        self.assertEqual(self.erros("Pato7Rio"), [])  # exatamente 8

    def test_exige_letras_e_numeros(self):
        self.assertTrue(any("letras e números" in e for e in self.erros("somenteletras")))
        self.assertTrue(any("letras e números" in e for e in self.erros("84712093")))

    def test_recusa_senhas_comuns(self):
        self.assertTrue(any("muito comum" in e for e in self.erros("password")))
        self.assertTrue(any("muito comum" in e for e in self.erros("12345678")))

    def test_recusa_nome_e_email_dentro_da_senha(self):
        for senha in ("maria12345", "XSILVA9876x", "Ab1-Maria-Z"):
            with self.subTest(senha=senha):
                self.assertTrue(any("nome ou e-mail" in e for e in self.erros(senha)))

    def test_dominio_do_email_nao_conta(self):
        # Só a parte antes do "@" é pessoal; o domínio é compartilhado por muita gente.
        self.assertEqual(self.erros("Fazenda-Boa-42"), [])

    def test_pedacos_curtos_do_nome_nao_dao_falso_positivo(self):
        # "da" e "de" têm menos de 3 letras e não contam como parte pessoal.
        self.assertEqual(self.erros("Cavalo-Azul-42", nome="Ana da Costa", email="ac@x.com"), [])

    def test_acentos_e_simbolos_contam_como_letras(self):
        self.assertEqual(self.erros("Ação-Boa-2024"), [])


@CONFIG
class AdminApiTests(SimpleTestCase):
    @mock.patch("contas.supabase_auth.requests.request")
    def test_criar_usuario_grava_o_cargo_em_app_metadata(self, request):
        request.return_value = _resposta(json={"id": "u1"})

        supabase_auth.create_user("a@b.com", "Senha-Forte-1", nome="Ana", cargo="administrador")

        (metodo, url), kwargs = request.call_args
        self.assertEqual((metodo, url), ("POST", "https://proj.supabase.co/auth/v1/admin/users"))
        self.assertEqual(kwargs["headers"]["apikey"], "service-key")
        corpo = kwargs["json"]
        # Cargo só em app_metadata (o usuário não edita); user_metadata leva só o nome.
        self.assertEqual(corpo["app_metadata"], {"cargo": "administrador"})
        self.assertEqual(corpo["user_metadata"], {"nome": "Ana"})
        self.assertTrue(corpo["email_confirm"])

    @mock.patch("contas.supabase_auth.requests.request")
    def test_atualizar_so_envia_o_que_mudou(self, request):
        request.return_value = _resposta()

        supabase_auth.update_user_admin("u1", cargo="operador")

        self.assertEqual(request.call_args.args, ("PUT", "https://proj.supabase.co/auth/v1/admin/users/u1"))
        self.assertEqual(request.call_args.kwargs["json"], {"app_metadata": {"cargo": "operador"}})

    @mock.patch("contas.supabase_auth.requests.request")
    def test_trocar_email_como_admin_dispensa_confirmacao(self, request):
        request.return_value = _resposta()
        supabase_auth.update_user_admin("u1", email="novo@b.com")
        self.assertEqual(request.call_args.kwargs["json"], {"email": "novo@b.com", "email_confirm": True})

    @mock.patch("contas.supabase_auth.requests.request")
    def test_listar_devolve_a_lista_de_usuarios(self, request):
        request.return_value = _resposta(json={"users": [{"id": "1"}, {"id": "2"}], "aud": "x"})
        self.assertEqual(supabase_auth.list_users(), [{"id": "1"}, {"id": "2"}])
        self.assertIn("/admin/users?", request.call_args.args[1])

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="")
    @mock.patch("contas.supabase_auth.requests.request")
    def test_sem_chave_de_servico_nenhuma_rota_admin_roda(self, request):
        self.assertFalse(supabase_auth.admin_habilitado())
        for chamada in (
            lambda: supabase_auth.list_users(),
            lambda: supabase_auth.get_user_admin("u1"),
            lambda: supabase_auth.create_user("a@b.com", "x", nome="A", cargo="operador"),
            lambda: supabase_auth.update_user_admin("u1", nome="A"),
            lambda: supabase_auth.delete_user("u1"),
        ):
            with self.assertRaises(supabase_auth.SupabaseAuthError):
                chamada()
        request.assert_not_called()


class PermissoesTests(SimpleTestCase):
    def test_cargo_vem_de_app_metadata(self):
        self.assertEqual(permissoes.cargo_da_conta({"app_metadata": {"cargo": "administrador"}}), "administrador")

    def test_user_metadata_nunca_concede_cargo(self):
        # O usuário edita user_metadata pela API pública: não pode valer como permissão.
        conta = {"user_metadata": {"cargo": "administrador"}, "app_metadata": {}}
        self.assertEqual(permissoes.cargo_da_conta(conta), "operador")
        self.assertEqual(permissoes.cargo_da_conta({"user_metadata": {"cargo": "administrador"}}), "operador")

    def test_cargo_desconhecido_ou_ausente_e_operador(self):
        for conta in ({}, {"app_metadata": None}, {"app_metadata": {"cargo": "root"}}):
            self.assertEqual(permissoes.cargo_da_conta(conta), "operador")

    def test_eh_administrador(self):
        self.assertTrue(permissoes.eh_administrador({"cargo": "administrador"}))
        self.assertFalse(permissoes.eh_administrador({"cargo": "operador"}))
        self.assertFalse(permissoes.eh_administrador(None))


class SessaoTests(SimpleTestCase):
    def test_login_guarda_o_cargo_de_app_metadata(self):
        request = mock.Mock(session={})
        session.save(request, {
            "access_token": "t", "user": {
                "id": "u1", "email": "a@b.com",
                "user_metadata": {"nome": "Ana", "cargo": "administrador"},   # autodeclarado: ignorado
                "app_metadata": {"cargo": "operador"},
            },
        })
        self.assertEqual(request.session["sb_cargo"], "operador")
        self.assertEqual(request.session["sb_nome"], "Ana")


class AdminRequiredTests(SimpleTestCase):
    def setUp(self):
        self.fabrica = RequestFactory()

    def _request(self):
        request = self.fabrica.get("/x/")
        # `flush` e `session` de mentira: o decorator só lê chaves e limpa a sessão.
        request.session = _SessaoFalsa({
            "sb_access_token": "tok", "sb_expires_at": int(time.time()) + 3600,
            "sb_user_id": "u1", "sb_email": "a@b.com", "sb_nome": "A", "sb_cargo": "administrador",
        })
        return request

    def _chamar(self, request):
        view = decorators.admin_required(lambda r: HttpResponse("ok"))
        return view(request)

    @mock.patch("contas.decorators.supabase_auth.get_user")
    def test_administrador_passa(self, get_user):
        get_user.return_value = {"app_metadata": {"cargo": "administrador"}}
        self.assertEqual(self._chamar(self._request()).status_code, 200)

    @mock.patch("contas.decorators.supabase_auth.get_user")
    def test_operador_recebe_403(self, get_user):
        get_user.return_value = {"app_metadata": {"cargo": "operador"}}
        with self.assertRaises(PermissionDenied):
            self._chamar(self._request())

    @mock.patch("contas.decorators.supabase_auth.get_user")
    def test_confere_o_cargo_no_supabase_e_nao_na_sessao(self, get_user):
        # A sessão ainda diz "administrador", mas a conta foi rebaixada: vale o Supabase.
        get_user.return_value = {"app_metadata": {"cargo": "operador"}}
        request = self._request()
        with self.assertRaises(PermissionDenied):
            self._chamar(request)
        self.assertEqual(request.session["sb_cargo"], "operador")

    @mock.patch("contas.decorators.supabase_auth.get_user")
    def test_conta_excluida_derruba_a_sessao(self, get_user):
        get_user.side_effect = supabase_auth.SupabaseAuthError("x", status_code=401)
        request = self._request()
        resposta = self._chamar(request)
        self.assertEqual(resposta.status_code, 302)
        self.assertIn("/?next=", resposta.url)
        self.assertTrue(request.session.limpa)

    @mock.patch("contas.decorators.supabase_auth.get_user")
    def test_falha_ao_verificar_nega_com_503(self, get_user):
        get_user.side_effect = supabase_auth.SupabaseAuthError("fora do ar")
        self.assertEqual(self._chamar(self._request()).status_code, 503)

    def test_sem_sessao_vai_para_o_login(self):
        request = self.fabrica.get("/x/")
        request.session = _SessaoFalsa({})
        self.assertEqual(self._chamar(request).status_code, 302)


class _SessaoFalsa(dict):
    """Sessão mínima (dict + flush) para testar decorators sem banco nem cookies."""

    limpa = False

    def flush(self):
        self.limpa = True
        self.clear()


@CONFIG
class ComandoDefinirCargoTests(SimpleTestCase):
    def _rodar(self, *args):
        saida = StringIO()
        call_command("definir_cargo", *args, stdout=saida)
        return saida.getvalue()

    @mock.patch("contas.management.commands.definir_cargo.supabase_auth.update_user_admin")
    @mock.patch("contas.management.commands.definir_cargo.supabase_auth.list_users")
    def test_promove_pelo_email_sem_diferenciar_maiusculas(self, list_users, update):
        list_users.return_value = [{"id": "u1", "email": "Ana@Fazenda.com"}, {"id": "u2", "email": "b@x.com"}]

        saida = self._rodar("ana@fazenda.com", "administrador")

        update.assert_called_once_with("u1", cargo="administrador")
        self.assertIn("administrador", saida)

    @mock.patch("contas.management.commands.definir_cargo.supabase_auth.update_user_admin")
    @mock.patch("contas.management.commands.definir_cargo.supabase_auth.list_users")
    def test_email_inexistente(self, list_users, update):
        list_users.return_value = []
        with self.assertRaisesMessage(CommandError, "Nenhuma conta"):
            self._rodar("ninguem@x.com", "administrador")
        update.assert_not_called()

    def test_cargo_invalido_e_recusado(self):
        with self.assertRaises(CommandError):
            self._rodar("a@b.com", "dono")


class IniciaisTests(SimpleTestCase):
    def test_primeira_e_ultima_palavra_do_nome(self):
        from . import perfil
        self.assertEqual(perfil.iniciais("Ana Souza Lima"), "AL")
        self.assertEqual(perfil.iniciais("  ana   souza "), "AS")

    def test_nome_de_uma_palavra_usa_as_duas_primeiras_letras(self):
        from . import perfil
        self.assertEqual(perfil.iniciais("Caio"), "CA")
        self.assertEqual(perfil.iniciais("X"), "X")

    def test_sem_nome_usa_o_email_e_por_ultimo_interrogacao(self):
        from . import perfil
        self.assertEqual(perfil.iniciais("", "bia@fazenda.com"), "B")
        self.assertEqual(perfil.iniciais(None, ""), "?")
