"""Gestão de usuários — só para administradores.

Tudo passa por `admin_required` (que confere o cargo no Supabase a cada chamada) e nenhuma ação
aceita a própria conta do administrador logado: ela se edita em Configurações. Essa regra é
checada aqui no servidor, não só escondida na tela.
"""
from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST

from contas import perfil, senhas, supabase_auth
from contas.decorators import admin_required
from contas.permissoes import ADMINISTRADOR, CARGOS, OPERADOR, cargo_da_conta


def _resumo(conta):
    """Dados da conta do Supabase no formato que as telas usam."""
    nome = (conta.get("user_metadata") or {}).get("nome") or ""
    cargo = cargo_da_conta(conta)
    return {
        "id": conta["id"],
        "nome": nome,
        "iniciais": perfil.iniciais(nome, conta.get("email") or ""),
        "email": conta.get("email") or "",
        "cargo": cargo,
        "cargo_label": CARGOS[cargo],
        "criado": parse_datetime(conta.get("created_at") or ""),
        "ultimo_acesso": parse_datetime(conta.get("last_sign_in_at") or ""),
    }


def _eh_a_propria(request, user_id):
    return str(user_id).lower() == (request.supabase_user["id"] or "").lower()


def _nao_habilitado(request):
    messages.error(request, "Gestão de usuários não habilitada.")
    return redirect("usuarios:index")


def _barrar_propria_conta(request, user_id):
    """Devolve um redirect se o alvo é o próprio administrador; senão, None."""
    if _eh_a_propria(request, user_id):
        messages.error(request, "Você não pode gerenciar a própria conta por aqui. Use Configurações.")
        return redirect("usuarios:index")
    return None


def _buscar_alvo(request, user_id):
    """Conta (dict do Supabase) ou None, já com a mensagem de erro registrada."""
    try:
        return supabase_auth.get_user_admin(user_id)
    except supabase_auth.SupabaseAuthError as exc:
        messages.error(request, exc.friendly_message)
        return None


def _validar_dados(nome, email, cargo):
    erros = []
    if not nome or not email:
        erros.append("Preencha nome e e-mail.")
    if cargo not in CARGOS:
        erros.append("Selecione um cargo válido.")
    return erros


# --------------------------------------------------------------------------
# Lista e criação
# --------------------------------------------------------------------------

def _tela_lista(request, **extra):
    contexto = {
        "pagina_ativa": "usuarios",
        "habilitado": supabase_auth.admin_habilitado(),
        "cargos": CARGOS.items(),
        "usuarios": [],
        "resumo": {"total": 0, "administradores": 0, "operadores": 0, "nunca_entraram": 0},
        "dados": {"cargo": OPERADOR},
        "novo_aberto": False,   # o formulário fica recolhido, a menos que tenha dado erro
    }
    if contexto["habilitado"]:
        try:
            contas = supabase_auth.list_users()
        except supabase_auth.SupabaseAuthError as exc:
            messages.error(request, exc.friendly_message)
        else:
            usuarios = [_resumo(c) for c in contas if not _eh_a_propria(request, c["id"])]
            usuarios.sort(key=lambda u: (u["nome"] or u["email"]).lower())
            contexto["usuarios"] = usuarios
            contexto["resumo"] = {
                "total": len(usuarios),
                "administradores": sum(1 for u in usuarios if u["cargo"] == ADMINISTRADOR),
                "operadores": sum(1 for u in usuarios if u["cargo"] == OPERADOR),
                "nunca_entraram": sum(1 for u in usuarios if u["ultimo_acesso"] is None),
            }
    contexto.update(extra)
    return render(request, "usuarios/index.html", contexto)


@admin_required
def index(request):
    return _tela_lista(request)


@admin_required
@require_POST
def criar(request):
    if not supabase_auth.admin_habilitado():
        return _nao_habilitado(request)

    nome = request.POST.get("nome", "").strip()
    email = request.POST.get("email", "").strip()
    senha = request.POST.get("senha", "")
    cargo = request.POST.get("cargo", OPERADOR)
    digitado = {"nome": nome, "email": email, "cargo": cargo}

    erros = _validar_dados(nome, email, cargo)
    erros += senhas.validar_nova_senha(senha, nome=nome, email=email)
    if erros:
        for erro in erros:
            messages.error(request, erro)
        return _tela_lista(request, dados=digitado, novo_aberto=True)

    try:
        supabase_auth.create_user(email, senha, nome=nome, cargo=cargo)
    except supabase_auth.SupabaseAuthError as exc:
        messages.error(request, exc.friendly_message)
        return _tela_lista(request, dados=digitado, novo_aberto=True)

    messages.success(request, f"Usuário {nome} criado. Ele já pode entrar com o e-mail e a senha definidos.")
    return redirect("usuarios:index")


# --------------------------------------------------------------------------
# Gerenciar um usuário
# --------------------------------------------------------------------------

def _tela_editar(request, conta, **extra):
    usuario = _resumo(conta)
    contexto = {
        "pagina_ativa": "usuarios",
        "usuario": usuario,
        "cargos": CARGOS.items(),
        "nome": usuario["nome"],
        "email": usuario["email"],
        "cargo": usuario["cargo"],
    }
    contexto.update(extra)
    return render(request, "usuarios/editar.html", contexto)


@admin_required
def editar(request, user_id):
    if not supabase_auth.admin_habilitado():
        return _nao_habilitado(request)
    if (resposta := _barrar_propria_conta(request, user_id)):
        return resposta

    conta = _buscar_alvo(request, user_id)
    if conta is None:
        return redirect("usuarios:index")
    return _tela_editar(request, conta)


@admin_required
@require_POST
def salvar(request, user_id):
    if not supabase_auth.admin_habilitado():
        return _nao_habilitado(request)
    if (resposta := _barrar_propria_conta(request, user_id)):
        return resposta

    conta = _buscar_alvo(request, user_id)
    if conta is None:
        return redirect("usuarios:index")
    atual = _resumo(conta)

    nome = request.POST.get("nome", "").strip()
    email = request.POST.get("email", "").strip()
    cargo = request.POST.get("cargo", "")
    digitado = {"nome": nome, "email": email, "cargo": cargo}

    erros = _validar_dados(nome, email, cargo)
    if erros:
        for erro in erros:
            messages.error(request, erro)
        return _tela_editar(request, conta, **digitado)

    mudancas = {}
    if nome != atual["nome"]:
        mudancas["nome"] = nome
    if email.lower() != atual["email"].lower():
        mudancas["email"] = email
    if cargo != atual["cargo"]:
        mudancas["cargo"] = cargo

    if not mudancas:
        messages.info(request, "Nenhuma alteração para salvar.")
        return redirect("usuarios:editar", user_id=user_id)

    try:
        supabase_auth.update_user_admin(user_id, **mudancas)
    except supabase_auth.SupabaseAuthError as exc:
        messages.error(request, exc.friendly_message)
        return _tela_editar(request, conta, **digitado)

    messages.success(request, f"Dados de {nome} atualizados.")
    return redirect("usuarios:editar", user_id=user_id)


@admin_required
@require_POST
def redefinir_senha(request, user_id):
    if not supabase_auth.admin_habilitado():
        return _nao_habilitado(request)
    if (resposta := _barrar_propria_conta(request, user_id)):
        return resposta

    conta = _buscar_alvo(request, user_id)
    if conta is None:
        return redirect("usuarios:index")
    alvo = _resumo(conta)

    nova = request.POST.get("nova_senha", "")
    confirmacao = request.POST.get("confirmar_senha", "")

    erros = senhas.validar_nova_senha(nova, nome=alvo["nome"], email=alvo["email"])
    if not erros and nova != confirmacao:
        erros.append("A confirmação não é igual à nova senha.")

    if erros:
        for erro in erros:
            messages.error(request, erro)
    else:
        try:
            supabase_auth.update_user_admin(user_id, password=nova)
        except supabase_auth.SupabaseAuthError as exc:
            messages.error(request, exc.friendly_message)
        else:
            messages.success(request, f"Senha de {alvo['nome'] or alvo['email']} redefinida.")
    return redirect("usuarios:editar", user_id=user_id)


@admin_required
@require_POST
def excluir(request, user_id):
    if not supabase_auth.admin_habilitado():
        return _nao_habilitado(request)
    if (resposta := _barrar_propria_conta(request, user_id)):
        return resposta

    if request.POST.get("confirmo") != "on":
        messages.error(request, "Marque a confirmação para excluir o usuário.")
        return redirect("usuarios:editar", user_id=user_id)

    conta = _buscar_alvo(request, user_id)
    if conta is None:
        return redirect("usuarios:index")
    alvo = _resumo(conta)

    try:
        supabase_auth.delete_user(user_id)
    except supabase_auth.SupabaseAuthError as exc:
        messages.error(request, exc.friendly_message)
        return redirect("usuarios:editar", user_id=user_id)

    messages.success(request, f"Usuário {alvo['nome'] or alvo['email']} excluído.")
    return redirect("usuarios:index")
