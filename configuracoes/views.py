from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from contas import perfil, senhas, session, supabase_auth
from contas.decorators import login_required
from contas.permissoes import CARGOS

# A tela mostra um cartão por vez, escolhido por ?secao=. Cada ação volta para o cartão em que estava.
SECOES = ("dados", "senha", "excluir")
SECAO_PADRAO = "dados"


def _secao(valor):
    return valor if valor in SECOES else SECAO_PADRAO


def _voltar(secao):
    return redirect(f"{reverse('configuracoes:index')}?secao={secao}")


def _tela(request, secao=SECAO_PADRAO, **extra):
    """Renderiza a tela; `extra` repõe o que o usuário digitou quando um formulário falha."""
    usuario = request.supabase_user
    contexto = {
        "pagina_ativa": "configuracoes",
        "secao": secao,
        "nome": usuario["nome"] or "",
        "email": usuario["email"] or "",
        "cargo": usuario["cargo"] or "",
        "cargo_label": CARGOS.get(usuario["cargo"], ""),
        "iniciais": perfil.iniciais(usuario["nome"], usuario["email"]),
        "exclusao_ativa": bool(settings.SUPABASE_SERVICE_ROLE_KEY),
    }
    contexto.update(extra)
    return render(request, "configuracoes/index.html", contexto)


def _senha_confere(request, senha):
    """Reconfirma a senha atual antes de operações sensíveis (e-mail, senha, exclusão).

    Faz um login novo no Supabase só para validar; a sessão devolvida é descartada.
    """
    if not senha:
        messages.error(request, "Informe sua senha atual para continuar.")
        return False
    try:
        supabase_auth.sign_in(request.supabase_user["email"], senha)
    except supabase_auth.SupabaseAuthError as exc:
        # 400 = credencial recusada; outros códigos/sem status = falha de rede ou do serviço.
        if exc.status_code == 400:
            messages.error(request, "Senha atual incorreta.")
        else:
            messages.error(request, exc.friendly_message)
        return False
    return True


@login_required
def index(request):
    return _tela(request, secao=_secao(request.GET.get("secao")))


@login_required
@require_POST
def salvar_perfil(request):
    usuario = request.supabase_user
    nome = request.POST.get("nome", "").strip()
    email = request.POST.get("email", "").strip()
    senha = request.POST.get("senha_atual", "")
    digitado = {"nome": nome, "email": email}

    if not nome or not email:
        messages.error(request, "Preencha nome e e-mail.")
        return _tela(request, "dados", **digitado)

    email_mudou = email.lower() != (usuario["email"] or "").lower()
    if nome == usuario["nome"] and not email_mudou:
        messages.info(request, "Nenhuma alteração para salvar.")
        return _voltar("dados")

    # Trocar o e-mail muda como a pessoa entra na conta, então exige a senha atual.
    if email_mudou and not _senha_confere(request, senha):
        return _tela(request, "dados", **digitado)

    try:
        atualizado = supabase_auth.update_user(
            request.session["sb_access_token"],
            email=email if email_mudou else None,
            # O cargo não passa por aqui: vive em app_metadata, que o usuário não altera.
            data={"nome": nome},
        )
    except supabase_auth.SupabaseAuthError as exc:
        messages.error(request, exc.friendly_message)
        return _tela(request, "dados", **digitado)

    session.update_profile(request, atualizado)

    if email_mudou and (atualizado.get("email") or "").lower() != email.lower():
        messages.success(
            request,
            f"Dados salvos. Enviamos um link de confirmação para {email}; "
            "o e-mail de acesso só muda depois que você confirmar.",
        )
    else:
        messages.success(request, "Dados da conta atualizados.")
    return _voltar("dados")


@login_required
@require_POST
def alterar_senha(request):
    atual = request.POST.get("senha_atual", "")
    nova = request.POST.get("nova_senha", "")
    confirmacao = request.POST.get("confirmar_senha", "")

    usuario = request.supabase_user
    erros = senhas.validar_nova_senha(nova, nome=usuario["nome"], email=usuario["email"])
    if nova and nova == atual:
        erros.append("A nova senha deve ser diferente da atual.")

    if erros:
        for erro in erros:
            messages.error(request, erro)
    elif nova != confirmacao:
        messages.error(request, "A confirmação não é igual à nova senha.")
    elif _senha_confere(request, atual):
        try:
            supabase_auth.update_user(request.session["sb_access_token"], password=nova)
        except supabase_auth.SupabaseAuthError as exc:
            messages.error(request, exc.friendly_message)
        else:
            messages.success(request, "Senha alterada com sucesso.")
    return _voltar("senha")


@login_required
@require_POST
def excluir_conta(request):
    if not settings.SUPABASE_SERVICE_ROLE_KEY:
        messages.error(request, "Exclusão não habilitada.")
        return _voltar("excluir")
    # A janela de confirmação da tela envia `confirmo`; sem ele (POST direto) não exclui.
    if request.POST.get("confirmo") != "on":
        messages.error(request, "Confirme a exclusão para continuar.")
        return _voltar("excluir")
    if not _senha_confere(request, request.POST.get("senha_atual", "")):
        return _voltar("excluir")

    try:
        supabase_auth.delete_user(request.supabase_user["id"])
    except supabase_auth.SupabaseAuthError as exc:
        messages.error(request, exc.friendly_message)
        return _voltar("excluir")

    session.clear(request)
    messages.success(request, "Sua conta foi excluída.")
    return redirect("contas:login")
