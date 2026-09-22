from functools import wraps
from urllib.parse import urlencode

from django.shortcuts import redirect
from django.urls import reverse

from . import session, supabase_auth


def login_required(view_func):
    """Exige uma sessão Supabase válida. Tenta renovar via refresh_token se o
    access_token expirou; se não conseguir, manda para o login com ?next=."""

    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if session.current_user(request) is None:
            return _redirect_to_login(request)

        if session.is_expired(request):
            try:
                session_data = supabase_auth.refresh_session(request.session["sb_refresh_token"])
            except supabase_auth.SupabaseAuthError:
                session.clear(request)
                return _redirect_to_login(request)
            session.save(request, session_data)

        return view_func(request, *args, **kwargs)

    return wrapper


def _redirect_to_login(request):
    login_url = reverse("contas:login")
    query = urlencode({"next": request.get_full_path()})
    return redirect(f"{login_url}?{query}")
