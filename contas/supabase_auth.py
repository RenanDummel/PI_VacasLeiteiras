"""Cliente REST minimalista para a API de Auth do Supabase (GoTrue).

Sem SDK: só os endpoints usados por login/cadastro/logout, via `requests`.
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
}


class SupabaseAuthError(Exception):
    """Erro ao chamar a API de Auth — `friendly_message` já é seguro para exibir ao usuário."""

    def __init__(self, friendly_message, *, status_code=None):
        super().__init__(friendly_message)
        self.friendly_message = friendly_message
        self.status_code = status_code


def _headers(access_token=None):
    # Supabase exige tanto `apikey` quanto `Authorization` em toda chamada;
    # para endpoints públicos (signup/login) o Bearer também é a anon key.
    return {
        "apikey": settings.SUPABASE_ANON_KEY,
        "Authorization": f"Bearer {access_token or settings.SUPABASE_ANON_KEY}",
        "Content-Type": "application/json",
    }


def _request(method, path, *, access_token=None, **kwargs):
    if not settings.SUPABASE_URL or not settings.SUPABASE_ANON_KEY:
        raise SupabaseAuthError(
            "Autenticação não configurada: defina SUPABASE_URL e SUPABASE_ANON_KEY no .env."
        )

    url = f"{settings.SUPABASE_URL}/auth/v1/{path}"
    try:
        response = requests.request(method, url, headers=_headers(access_token), timeout=10, **kwargs)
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
