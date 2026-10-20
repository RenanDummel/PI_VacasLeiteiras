"""Guarda a sessão do Supabase Auth (tokens + dados do usuário) na sessão do Django.

Não usamos django.contrib.auth.User: a identidade "de verdade" vive no Supabase,
o Django só guarda os tokens da sessão atual no cookie de sessão assinado.
"""
import time

SESSION_KEY = "sb_access_token"


def save(request, session_data):
    """Persiste os dados retornados por sign_up/sign_in/refresh_session."""
    user = session_data.get("user") or {}
    metadata = user.get("user_metadata") or {}

    request.session["sb_access_token"] = session_data["access_token"]
    request.session["sb_refresh_token"] = session_data.get("refresh_token", "")
    request.session["sb_expires_at"] = int(time.time()) + session_data.get("expires_in", 3600)
    request.session["sb_user_id"] = user.get("id")
    request.session["sb_email"] = user.get("email")
    request.session["sb_nome"] = metadata.get("nome", "")
    request.session["sb_cargo"] = metadata.get("cargo", "operador")


def clear(request):
    request.session.flush()


def is_expired(request):
    return time.time() >= request.session.get("sb_expires_at", 0)


def current_user(request):
    """Retorna um dict com os dados do usuário logado, ou None se não houver sessão."""
    if not request.session.get(SESSION_KEY):
        return None
    return {
        "id": request.session.get("sb_user_id"),
        "email": request.session.get("sb_email"),
        "nome": request.session.get("sb_nome"),
        "cargo": request.session.get("sb_cargo"),
    }
