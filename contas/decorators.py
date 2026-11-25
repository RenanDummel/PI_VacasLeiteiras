from functools import wraps
from urllib.parse import urlencode

from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import redirect
from django.urls import reverse

from . import permissoes, session, supabase_auth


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


def admin_required(view_func):
    """Só administradores. Confirma o cargo no Supabase a cada chamada, não na sessão.

    A sessão guarda o cargo de quando a pessoa entrou; sem essa conferência, um administrador
    rebaixado ou excluído continuaria com poder até a sessão expirar. Também derruba a sessão
    se a conta deixou de existir.
    """

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        try:
            conta = supabase_auth.get_user(request.session["sb_access_token"])
        except supabase_auth.SupabaseAuthError as exc:
            if exc.status_code in (401, 403, 404):
                session.clear(request)
                return _redirect_to_login(request)
            # Sem conseguir confirmar o cargo, nega em vez de presumir que ainda vale.
            return HttpResponse(
                "Não foi possível verificar suas permissões agora. Tente novamente.", status=503,
            )

        cargo = permissoes.cargo_da_conta(conta)
        session.update_cargo(request, cargo)
        if cargo != permissoes.ADMINISTRADOR:
            raise PermissionDenied
        return view_func(request, *args, **kwargs)

    return wrapper


def _redirect_to_login(request):
    login_url = reverse("contas:login")
    query = urlencode({"next": request.get_full_path()})
    return redirect(f"{login_url}?{query}")
