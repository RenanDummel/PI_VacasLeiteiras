"""Cliente REST minimalista para a API de Auth do Supabase (GoTrue).

Sem SDK: só os endpoints usados por login/logout, perfil e gestão de usuários, via `requests`.
Docs: https://supabase.com/docs/reference/auth
"""
from django.conf import settings

import requests

# Mensagens de erro do GoTrue traduzidas para o que aparece na tela.
_KNOWN_ERRORS = {
    "Invalid login credentials": "E-mail ou senha inválidos.",
    "User already registered": "Já existe uma conta com este e-mail.",
    "Email not confirmed": "Confirme seu e-mail antes de entrar (verifique sua caixa de entrada).",
    "Password should be at least 6 characters": "A senha deve ter pelo menos 6 caracteres.",
    "New password should be different from the old password.": "A nova senha deve ser diferente da atual.",
    "A user with this email address has already been registered": "Já existe uma conta com este e-mail.",
    "Unable to validate email address: invalid format": "E-mail em formato inválido.",
    "User not found": "Usuário não encontrado.",
}


class SupabaseAuthError(Exception):
    """Erro ao chamar a API de Auth — `friendly_message` já é seguro para exibir ao usuário."""

    def __init__(self, friendly_message, *, status_code=None):
        super().__init__(friendly_message)
        self.friendly_message = friendly_message
        self.status_code = status_code


def _headers(access_token=None, api_key=None):
    # Supabase exige tanto `apikey` quanto `Authorization` em toda chamada;
    # para endpoints públicos (signup/login) o Bearer também é a anon key.
    # `api_key` troca a anon key pela chave de admin (service_role), só para as rotas /admin.
    chave = api_key or settings.SUPABASE_ANON_KEY
    return {
        "apikey": chave,
        "Authorization": f"Bearer {access_token or chave}",
        "Content-Type": "application/json",
    }


def _request(method, path, *, access_token=None, api_key=None, **kwargs):
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        raise SupabaseAuthError(
            "Autenticação não configurada: defina SUPABASE_URL e SUPABASE_ANON_KEY no .env."
        )

    url = f"{settings.SUPABASE_URL}/auth/v1/{path}"
    try:
        response = requests.request(
            method, url, headers=_headers(access_token, api_key), timeout=10, **kwargs,
        )
    except requests.RequestException as exc:
        raise SupabaseAuthError(
            "Não foi possível conectar ao serviço de autenticação. Tente novamente."
        ) from exc

    try:
        payload = response.json() if response.content else {}
    except ValueError:
        # Resposta não-JSON (ex.: erro 502 em HTML de um proxy).
        payload = {}

    if response.status_code >= 400:
        raise SupabaseAuthError(_friendly_error(payload), status_code=response.status_code)

    return payload


def _friendly_error(payload):
    raw = payload.get("error_description") or payload.get("msg") or payload.get("error") or ""
    return _KNOWN_ERRORS.get(raw, raw or "Não foi possível completar a operação.")


def sign_up(email, password, user_metadata=None):
    """Cria a conta no Supabase Auth. Retorna a sessão (access_token) se a confirmação
    de e-mail estiver desativada no projeto, ou um payload sem sessão caso contrário."""
    return _request(
        "POST", "signup",
        json={"email": email, "password": password, "data": user_metadata or {}},
    )


def sign_in(email, password):
    """Autentica por e-mail/senha. Retorna a sessão (access_token, refresh_token, user)."""
    return _request("POST", "token?grant_type=password", json={"email": email, "password": password})


def refresh_session(refresh_token):
    """Troca um refresh_token por uma nova sessão, usado quando o access_token expira."""
    return _request("POST", "token?grant_type=refresh_token", json={"refresh_token": refresh_token})


def sign_out(access_token):
    """Invalida o refresh_token no Supabase. Best-effort: a sessão local é limpa de qualquer forma."""
    try:
        _request("POST", "logout", access_token=access_token, json={})
    except SupabaseAuthError:
        pass


def update_user(access_token, *, email=None, password=None, data=None):
    """Atualiza a conta do próprio usuário (PUT /user) com o token dele.

    `data` é mesclado em user_metadata. Trocar o e-mail pode exigir confirmação por link:
    nesse caso a resposta traz `new_email` e o `email` só muda depois de confirmado.
    Retorna o usuário atualizado.
    """
    corpo = {}
    if email is not None:
        corpo["email"] = email
    if password is not None:
        corpo["password"] = password
    if data is not None:
        corpo["data"] = data
    return _request("PUT", "user", access_token=access_token, json=corpo)


def get_user(access_token):
    """Usuário atual segundo o Supabase (GET /user), com os dados de agora — não os da sessão local.
    Também serve para confirmar que o token ainda vale e que a conta continua existindo."""
    return _request("GET", "user", access_token=access_token)


# --------------------------------------------------------------------------
# Rotas de admin (/auth/v1/admin/...): exigem a chave service_role, que fica só no servidor.
# --------------------------------------------------------------------------

def admin_habilitado():
    return bool(settings.SUPABASE_SERVICE_ROLE_KEY)


def _admin(method, path, **kwargs):
    if not admin_habilitado():
        raise SupabaseAuthError(
            "Gestão de contas não configurada: defina SUPABASE_SERVICE_ROLE_KEY no .env."
        )
    return _request(method, f"admin/{path}", api_key=settings.SUPABASE_SERVICE_ROLE_KEY, **kwargs)


def list_users(per_page=1000):
    """Todas as contas (uma página grande: o sistema tem poucos usuários)."""
    return _admin("GET", f"users?page=1&per_page={per_page}").get("users", [])


def get_user_admin(user_id):
    return _admin("GET", f"users/{user_id}")


def create_user(email, password, *, nome, cargo):
    """Cria a conta já confirmada (o administrador quem cadastra, então não há link de e-mail).

    O cargo vai em `app_metadata`: só a chave de servidor escreve ali. Em `user_metadata` o
    próprio usuário poderia se promover chamando a API do Supabase com o token dele.
    """
    return _admin("POST", "users", json={
        "email": email, "password": password, "email_confirm": True,
        "user_metadata": {"nome": nome}, "app_metadata": {"cargo": cargo},
    })


def update_user_admin(user_id, *, email=None, password=None, nome=None, cargo=None):
    """Altera a conta de outro usuário. Só envia o que foi informado."""
    corpo = {}
    if email is not None:
        corpo["email"] = email
        corpo["email_confirm"] = True   # troca direta, sem exigir o link de confirmação
    if password is not None:
        corpo["password"] = password
    if nome is not None:
        corpo["user_metadata"] = {"nome": nome}
    if cargo is not None:
        corpo["app_metadata"] = {"cargo": cargo}
    return _admin("PUT", f"users/{user_id}", json=corpo)


def delete_user(user_id):
    """Exclui a conta definitivamente. O Supabase não permite que o usuário se exclua só com o
    token dele: exige a chave service_role."""
    _admin("DELETE", f"users/{user_id}")
