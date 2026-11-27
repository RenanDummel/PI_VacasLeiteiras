"""Regras do lançamento manual de ordenhas: leitura dos litros digitados, gravação e consulta por dia.

O model `Ordenha` vive em `relatorios.models` (os relatórios já o usavam); aqui fica só o lançamento.
"""
import math
from datetime import date, datetime, time, timedelta

from django.db import transaction
from django.db.models import Avg, F, OuterRef, Subquery
from django.utils import timezone

from rebanho.models import Vaca
from relatorios.models import Ordenha

# Acima disso numa única ordenha é quase certamente erro de digitação (ex.: 185 no lugar de 18,5).
LITROS_MAX = 60

# Folga para o relógio de quem lança estar um pouco adiantado em relação ao servidor.
TOLERANCIA_FUTURO = timedelta(minutes=5)


class ErroOrdenha(Exception):
    """Falha de regra de negócio; a mensagem já é própria para exibir ao usuário."""


def ler_litros(texto):
    """Converte o que foi digitado em litros. Devolve (valor, erro); campo em branco = (None, None).

    Aceita vírgula ou ponto como separador decimal ("18,5" ou "18.5").
    """
    texto = (texto or "").strip().replace(",", ".")
    if not texto:
        return None, None
    try:
        valor = float(texto)
    except ValueError:
        return None, "Digite só números (ex.: 18,5)."
    if not math.isfinite(valor):
        return None, "Digite só números (ex.: 18,5)."
    if valor <= 0:
        return None, "Use um valor maior que zero ou deixe em branco."
    if valor > LITROS_MAX:
        return None, f"Acima de {LITROS_MAX} L: confira o valor."
    return round(valor, 2), None


def ler_data_hora(data_texto, hora_texto, agora=None):
    """Junta a data (AAAA-MM-DD) e o horário (HH:MM) do formulário. Devolve (datetime, erro)."""
    agora = agora or timezone.now()
    try:
        dia = date.fromisoformat(data_texto or "")
        hora = time.fromisoformat(hora_texto or "")
    except ValueError:
        return None, "Informe a data e o horário da ordenha."

    momento = timezone.make_aware(datetime.combine(dia, hora.replace(second=0, microsecond=0)))
    if momento > agora + TOLERANCIA_FUTURO:
        return None, "A data e o horário da ordenha não podem estar no futuro."
    return momento, None


def validar_lancamento(dados, vacas, agora=None):
    """Lê o formulário de lançamento.

    Devolve (data_hora, registros, erro_geral, erros_por_vaca), em que `registros` é a lista
    [(vaca, litros)] só das vacas preenchidas: as que ficaram em branco não foram ordenhadas.
    """
    data_hora, erro = ler_data_hora(dados.get("data"), dados.get("hora"), agora)

    registros, erros = [], {}
    for vaca in vacas:
        litros, erro_vaca = ler_litros(dados.get(f"litros_{vaca.vac_id}"))
        if erro_vaca:
            erros[vaca.vac_id] = erro_vaca
        elif litros is not None:
            registros.append((vaca, litros))

    if erro is None and not registros and not erros:
        erro = "Preencha os litros de pelo menos uma vaca."
    return data_hora, registros, erro, erros


def vacas_para_lancamento():
    """Vacas ativas, com a última ordenha e a média por ordenha de cada uma (referência na tela)."""
    da_vaca = Ordenha.objects.filter(ord_vac=OuterRef("pk"))
    ultima = da_vaca.order_by(F("ord_data_hora").desc(nulls_last=True), "-ord_id")
    media = da_vaca.order_by().values("ord_vac").annotate(m=Avg("ord_litros")).values("m")
    return (
        Vaca.objects
        .filter(vac_ativa=True)
        .annotate(
            ultima_litros=Subquery(ultima.values("ord_litros")[:1]),
            ultima_data=Subquery(ultima.values("ord_data_hora")[:1]),
            media_litros=Subquery(media[:1]),
        )
        .order_by("vac_nome")
    )


def salvar(registros, data_hora):
    """Grava as ordenhas. Devolve (gravadas, repetidas), ambas listas de (vaca, litros).

    Vaca que já tem ordenha exatamente nesse horário é pulada: protege contra o mesmo
    formulário enviado duas vezes (duplo clique, botão "voltar" do navegador).
    """
    with transaction.atomic():
        ja_lancadas = set(
            Ordenha.objects
            .filter(ord_data_hora=data_hora, ord_vac_id__in=[v.vac_id for v, _ in registros])
            .values_list("ord_vac_id", flat=True)
        )
        gravadas = [(v, l) for v, l in registros if v.vac_id not in ja_lancadas]
        repetidas = [(v, l) for v, l in registros if v.vac_id in ja_lancadas]
        Ordenha.objects.bulk_create([
            Ordenha(ord_vac=v, ord_litros=l, ord_data_hora=data_hora) for v, l in gravadas
        ])
    return gravadas, repetidas


def ordenhas_do_dia(dia):
    """Ordenhas do dia (no fuso local), da mais recente para a mais antiga, e o resumo do dia."""
    inicio = timezone.make_aware(datetime.combine(dia, time.min))
    ordenhas = list(
        Ordenha.objects
        .filter(ord_data_hora__gte=inicio, ord_data_hora__lt=inicio + timedelta(days=1))
        .select_related("ord_vac")
        .order_by("-ord_data_hora", "ord_vac__vac_nome")
    )
    litros = [o.ord_litros for o in ordenhas if o.ord_litros is not None]
    resumo = {
        "qtd": len(ordenhas),
        "vacas": len({o.ord_vac_id for o in ordenhas}),
        "total": sum(litros),
        "media": sum(litros) / len(litros) if litros else None,
    }
    return ordenhas, resumo


def excluir(ord_id):
    """Apaga um lançamento (para corrigir erro de digitação). Devolve a ordenha apagada."""
    ordenha = Ordenha.objects.select_related("ord_vac").filter(pk=ord_id).first()
    if ordenha is None:
        raise ErroOrdenha("Essa ordenha não existe mais.")
    Ordenha.objects.filter(pk=ord_id).delete()
    return ordenha
