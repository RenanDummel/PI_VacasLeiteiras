"""Cargos do sistema e como descobrir o cargo de uma conta do Supabase."""

OPERADOR = "operador"
ADMINISTRADOR = "administrador"

CARGOS = {
    OPERADOR: "Operador",
    ADMINISTRADOR: "Administrador",
}


def cargo_da_conta(usuario):
    """Cargo de um usuário do Supabase (dict da API), lido de `app_metadata`.

    Nunca de `user_metadata`: esse campo o próprio usuário consegue editar pela API pública,
    então qualquer um poderia se declarar administrador. Cargo desconhecido ou ausente = operador.
    """
    cargo = (usuario.get("app_metadata") or {}).get("cargo")
    return cargo if cargo in CARGOS else OPERADOR


def eh_administrador(usuario_sessao):
    return bool(usuario_sessao) and usuario_sessao.get("cargo") == ADMINISTRADOR
