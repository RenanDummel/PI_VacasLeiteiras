from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import session, supabase_auth


def _safe_next(request, next_url):
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        return next_url
    return reverse("dashboard:visao_geral")


def login_view(request):
    next_url = request.POST.get("next") or request.GET.get("next", "")

    if session.current_user(request):
        return redirect(_safe_next(request, next_url))

    email = ""
    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        senha = request.POST.get("senha", "")

        try:
            session_data = supabase_auth.sign_in(email, senha)
        except supabase_auth.SupabaseAuthError as exc:
            messages.error(request, exc.friendly_message)
        else:
            session.save(request, session_data)
            return redirect(_safe_next(request, next_url))

    # Em caso de erro, reexibe o formulário com o e-mail preenchido (senha nunca é
    # devolvida) e mantém o "next" para não perder o redirecionamento pretendido.
    return render(request, "contas/login.html", {"email": email, "next": next_url})


@require_POST
def logout_view(request):
    access_token = request.session.get("sb_access_token")
    if access_token:
        supabase_auth.sign_out(access_token)
    session.clear(request)
    return redirect("contas:login")
