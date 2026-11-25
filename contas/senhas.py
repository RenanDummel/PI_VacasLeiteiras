"""Regras básicas para definir uma senha nova (troca de senha e contas criadas por administradores).

Valem no nosso servidor, antes de chamar o Supabase — que só exige o mínimo de 6 caracteres.
"""
import re

from django.contrib.auth.password_validation import CommonPasswordValidator
from django.core.exceptions import ValidationError

SENHA_MIN = 8
DICA = f"Mínimo de {SENHA_MIN} caracteres, com letras e números."

# Pedaços do nome/e-mail menores que isso (ex.: "da", "jo") dariam falso positivo.
_TAMANHO_MIN_PEDACO = 3

_comum = CommonPasswordValidator()


def _pedacos_pessoais(nome, email):
    """Partes do nome e do e-mail que não devem aparecer dentro da senha."""
    texto = f"{nome or ''} {(email or '').split('@')[0]}"
    pedacos = re.split(r"[^\w]+", texto.lower())
    return {p for p in pedacos if len(p) >= _TAMANHO_MIN_PEDACO}


def validar_nova_senha(senha, *, nome="", email=""):
    """Devolve a lista de problemas da senha (vazia = aceita)."""
    erros = []

    if len(senha) < SENHA_MIN:
        erros.append(f"A senha deve ter pelo menos {SENHA_MIN} caracteres.")
    if not (re.search(r"[^\W\d_]", senha) and re.search(r"\d", senha)):
        erros.append("A senha deve ter letras e números.")

    try:
        _comum.validate(senha)
    except ValidationError:
        erros.append("Essa senha é muito comum. Escolha outra.")

    minuscula = senha.lower()
    if any(p in minuscula for p in _pedacos_pessoais(nome, email)):
        erros.append("A senha não pode conter seu nome ou e-mail.")

    return erros
