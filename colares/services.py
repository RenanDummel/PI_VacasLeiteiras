"""Regras da tela de Colares: situação da leitura, lista com filtros e (des)vinculação a vacas.

O model `Colar` vive em `rebanho.models` (a coleira nasce junto do cadastro da vaca); aqui fica
só a gestão do inventário de coleiras.
"""
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from rebanho.models import Colar, Vaca
from relatorios.services import TEMP_MAX_NORMAL, TEMP_MIN_NORMAL

# Uma coleira que não reporta há mais que isso é tratada como atrasada (bateria, sinal...).
LIMITE_LEITURA = timedelta(hours=1)

# código -> rótulo.
SITUACOES_LEITURA = {
    "em_dia": "Em dia",
    "atrasada": "Atrasada",
    "sem_leitura": "Sem leitura",
    "inativa": "Inativa",
}
VINCULOS = {
    "vinculada": "Vinculada",
    "disponivel": "Disponível",
}


def situacao_leitura(data_hora, agora, vinculada=True):
    """'inativa' (sem vaca), 'em_dia', 'atrasada' (passou do limite) ou 'sem_leitura' (nunca reportou).

    Coleira sem vaca está inativa, e é calculado na hora, não gravado: ao desvincular o status
    muda sozinho, e ao vincular de novo volta a refletir a última leitura. Uma coleira parada
    no estoque também não deve contar como "atrasada".
    """
    if not vinculada:
        return "inativa"
    if data_hora is None:
        return "sem_leitura"
    if agora - data_hora > LIMITE_LEITURA:
        return "atrasada"
    return "em_dia"


def temperatura_anormal(temperatura):
    """True se há leitura e ela está fora da faixa normal; sem leitura não é 'anormal'."""
    return temperatura is not None and not (TEMP_MIN_NORMAL <= temperatura <= TEMP_MAX_NORMAL)


def montar_lista(vinculo="", leitura="", agora=None):
    """Linhas (uma por coleira) e o resumo. O resumo ignora os filtros, como nos relatórios."""
    agora = agora or timezone.now()
    colares = list(Colar.objects.select_related("col_vac").order_by("col_id"))

    linhas = []
    for c in colares:
        leitura_codigo = situacao_leitura(c.col_data_hora, agora, vinculada=c.col_vac is not None)
        linhas.append({
            "colar": c,
            "vaca": c.col_vac,
            "temperatura": c.col_temperatura,
            "anormal": temperatura_anormal(c.col_temperatura),
            "data_hora": c.col_data_hora,
            "leitura": leitura_codigo,
            "leitura_label": SITUACOES_LEITURA[leitura_codigo],
        })

    resumo = {
        "total": len(linhas),
        "vinculadas": sum(1 for l in linhas if l["vaca"] is not None),
        "disponiveis": sum(1 for l in linhas if l["vaca"] is None),
        # Só conta coleira em uso: as inativas (sem vaca) não são motivo de alerta.
        "sem_leitura_recente": sum(1 for l in linhas if l["leitura"] in ("atrasada", "sem_leitura")),
        "anormais": sum(1 for l in linhas if l["anormal"]),
    }

    if vinculo == "vinculada":
        linhas = [l for l in linhas if l["vaca"] is not None]
    elif vinculo == "disponivel":
        linhas = [l for l in linhas if l["vaca"] is None]
    if leitura in SITUACOES_LEITURA:
        linhas = [l for l in linhas if l["leitura"] == leitura]

    return linhas, resumo


def vacas_sem_coleira():
    """Vacas ativas que ainda não têm coleira — as únicas que podem receber uma.

    O banco não tem UNIQUE em colar.col_vac_id, então "uma coleira por vaca" é regra daqui.
    """
    return Vaca.objects.filter(vac_ativa=True, colares__isnull=True).order_by("vac_nome")


class ErroColar(Exception):
    """Falha de regra de negócio; a mensagem já é própria para exibir ao usuário."""


def criar_coleira():
    """Cadastra uma coleira nova, ainda sem vaca e sem leitura.

    `col_data_hora=None` explícito: sem isso o banco gravaria now() e a coleira nova
    pareceria ter acabado de reportar.
    """
    return Colar.objects.create(col_data_hora=None)


def vincular(colar_id, vaca_id):
    """Liga uma coleira livre a uma vaca ativa que ainda não tem coleira."""
    with transaction.atomic():
        vaca = Vaca.objects.select_for_update().filter(pk=vaca_id, vac_ativa=True).first()
        if vaca is None:
            raise ErroColar("Selecione uma vaca ativa.")
        if Colar.objects.filter(col_vac=vaca).exists():
            raise ErroColar(f"{vaca} já tem uma coleira. Desvincule-a antes.")
        # Condicional no UPDATE: se alguém vinculou a coleira antes, nenhuma linha muda.
        if not Colar.objects.filter(pk=colar_id, col_vac__isnull=True).update(col_vac=vaca):
            raise ErroColar("Essa coleira não está disponível.")
    return vaca


def desvincular(colar_id):
    """Solta a coleira da vaca. Devolve a vaca que a tinha (ou None se já estava livre)."""
    colar = Colar.objects.select_related("col_vac").filter(pk=colar_id).first()
    if colar is None:
        raise ErroColar("Coleira não encontrada.")
    vaca = colar.col_vac
    Colar.objects.filter(pk=colar_id).update(col_vac=None)
    return vaca
