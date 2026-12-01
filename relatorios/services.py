"""Regras dos relatórios (produção × temperatura, umidade, pH, THI) e dados da Visão Geral."""
from datetime import datetime, time, timedelta

from django.db.models import Avg, Count, F, Max, Min, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone
from django.utils.timesince import timesince

from rebanho.models import Vaca

from .models import Alerta, Ordenha, Sensor

# Faixa de temperatura corporal considerada normal para bovinos (°C).
TEMP_MIN_NORMAL = 37.5
TEMP_MAX_NORMAL = 39.5

# Produção abaixo dessa fração da média do rebanho é tratada como queda de produção.
FRACAO_PRODUCAO_BAIXA = 0.8

# código -> (rótulo, prioridade). Menor prioridade aparece primeiro na tabela.
SITUACOES = {
    "investigar": ("Investigar", 0),
    "temperatura": ("Temperatura anormal", 1),
    "producao": ("Produção baixa", 2),
    "ok": ("Normal", 3),
    "sem_dados": ("Sem leitura", 4),
}
SITUACOES_EM_ATENCAO = ("investigar", "temperatura", "producao")


def classificar(temperatura, media_litros, media_rebanho):
    """Devolve o código da situação da vaca cruzando temperatura e produção.

    `temperatura` e `media_litros` podem ser None (sem coleira/leitura, sem ordenhas).
    """
    temp_anormal = temperatura is not None and not (
        TEMP_MIN_NORMAL <= temperatura <= TEMP_MAX_NORMAL
    )
    producao_baixa = bool(
        media_litros is not None
        and media_rebanho
        and media_litros < media_rebanho * FRACAO_PRODUCAO_BAIXA
    )

    if temp_anormal and producao_baixa:
        return "investigar"
    if temp_anormal:
        return "temperatura"
    if producao_baixa:
        return "producao"
    if temperatura is None:
        return "sem_dados"
    return "ok"


def montar_relatorio(raca_id=None, situacao=None):
    """Monta as linhas (uma por vaca ativa) e o resumo do rebanho.

    A média do rebanho é calculada antes dos filtros, para que filtrar por raça ou
    situação não mude o critério de "produção baixa".
    """
    vacas = list(
        Vaca.objects
        .filter(vac_ativa=True)
        .select_related("vac_rac")
        .prefetch_related("colares")
        .annotate(
            qtd_ordenhas=Count("ordenhas"),
            total_litros=Sum("ordenhas__ord_litros"),
            media_litros=Avg("ordenhas__ord_litros"),
        )
        .order_by("vac_nome")
    )

    com_producao = [v.media_litros for v in vacas if v.media_litros is not None]
    media_rebanho = sum(com_producao) / len(com_producao) if com_producao else None

    linhas = []
    for vaca in vacas:
        colares = list(vaca.colares.all())
        leituras = [c.col_temperatura for c in colares if c.col_temperatura is not None]
        # Com mais de uma coleira vale a maior leitura: para achar doença, o pior caso importa.
        temperatura = max(leituras) if leituras else None
        codigo = classificar(temperatura, vaca.media_litros, media_rebanho)
        linhas.append({
            "vaca": vaca,
            "temperatura": temperatura,
            "tem_coleira": bool(colares),
            "media_litros": vaca.media_litros,
            "total_litros": vaca.total_litros,
            "qtd_ordenhas": vaca.qtd_ordenhas,
            "situacao": codigo,
            "situacao_label": SITUACOES[codigo][0],
        })

    resumo = {
        "total_vacas": len(linhas),
        "total_litros": sum(l["total_litros"] or 0 for l in linhas),
        "media_rebanho": media_rebanho,
        "em_atencao": sum(1 for l in linhas if l["situacao"] in SITUACOES_EM_ATENCAO),
        "sem_leitura": sum(1 for l in linhas if l["temperatura"] is None),
    }

    if raca_id is not None:
        linhas = [l for l in linhas if l["vaca"].vac_rac_id == raca_id]
    if situacao in SITUACOES:
        linhas = [l for l in linhas if l["situacao"] == situacao]

    # Casos mais graves primeiro; sort é estável, então dentro da mesma situação segue a ordem alfabética.
    linhas.sort(key=lambda l: SITUACOES[l["situacao"]][1])

    return linhas, resumo


def _producao_rebanho():
    """Produção de leite das vacas ativas: nº de ordenhas, total e média por ordenha."""
    return Ordenha.objects.filter(ord_vac__vac_ativa=True).aggregate(
        qtd=Count("ord_id"), total=Sum("ord_litros"), media=Avg("ord_litros"),
    )


# --------------------------------------------------------------------------
# Umidade do estábulo (HU02)
# --------------------------------------------------------------------------

# Faixa de umidade relativa (%) considerada adequada para o estábulo.
UMIDADE_MIN_IDEAL = 60.0
UMIDADE_MAX_IDEAL = 80.0

# código -> (rótulo, prioridade).
SITUACOES_UMIDADE = {
    "alta": ("Umidade alta", 0),
    "baixa": ("Umidade baixa", 1),
    "ideal": ("Ideal", 2),
    "sem_dados": ("Sem leitura", 3),
}


def classificar_umidade(umidade):
    """Devolve o código da situação de uma leitura de umidade (None = sem leitura)."""
    if umidade is None:
        return "sem_dados"
    if umidade > UMIDADE_MAX_IDEAL:
        return "alta"
    if umidade < UMIDADE_MIN_IDEAL:
        return "baixa"
    return "ideal"


def montar_relatorio_umidade(situacao=None):
    """Monta as linhas (uma por sensor), o resumo de umidade e a produção do rebanho.

    Os sensores não têm vínculo com as vacas nem com as ordenhas, então a produção é o
    acumulado do rebanho todo, ao lado da umidade atual — não há cruzamento por dia.
    """
    sensores = list(Sensor.objects.order_by("sen_id"))

    linhas = []
    for sensor in sensores:
        codigo = classificar_umidade(sensor.sen_umidade)
        linhas.append({
            "sensor": sensor,
            "umidade": sensor.sen_umidade,
            "situacao": codigo,
            "situacao_label": SITUACOES_UMIDADE[codigo][0],
        })

    leituras = [s.sen_umidade for s in sensores if s.sen_umidade is not None]
    media = sum(leituras) / len(leituras) if leituras else None

    alertas = Alerta.objects.filter(ale_campo="umidade").aggregate(qtd=Count("ale_id"), maior=Max("ale_valor"))

    producao = _producao_rebanho()

    resumo = {
        "total_sensores": len(sensores),
        "media": media,
        "minima": min(leituras) if leituras else None,
        "maxima": max(leituras) if leituras else None,
        "situacao_media": classificar_umidade(media),
        "fora_da_faixa": sum(1 for l in linhas if l["situacao"] in ("alta", "baixa")),
        "sem_leitura": sum(1 for l in linhas if l["situacao"] == "sem_dados"),
        "alertas_qtd": alertas["qtd"],
        "alertas_maior": alertas["maior"],
        "producao_qtd": producao["qtd"],
        "producao_total": producao["total"] or 0,
        "producao_media": producao["media"],
    }
    resumo["situacao_media_label"] = SITUACOES_UMIDADE[resumo["situacao_media"]][0]

    if situacao in SITUACOES_UMIDADE:
        linhas = [l for l in linhas if l["situacao"] == situacao]

    linhas.sort(key=lambda l: SITUACOES_UMIDADE[l["situacao"]][1])

    return linhas, resumo


# --------------------------------------------------------------------------
# pH da água (HU12)
# --------------------------------------------------------------------------

# Faixa de pH considerada adequada para a água de consumo das vacas.
PH_MIN_IDEAL = 6.5
PH_MAX_IDEAL = 7.5

# código -> (rótulo, prioridade).
SITUACOES_PH = {
    "alto": ("pH alto (alcalina)", 0),
    "baixo": ("pH baixo (ácida)", 1),
    "ideal": ("Ideal", 2),
    "sem_dados": ("Sem leitura", 3),
}


def classificar_ph(ph):
    """Devolve o código da situação de uma leitura de pH (None = sem leitura)."""
    if ph is None:
        return "sem_dados"
    if ph > PH_MAX_IDEAL:
        return "alto"
    if ph < PH_MIN_IDEAL:
        return "baixo"
    return "ideal"


def montar_relatorio_ph(situacao=None):
    """Monta as linhas (uma por sensor), o resumo de pH da água e a produção do rebanho.

    Mesma limitação do relatório de umidade: os sensores não têm vínculo com as ordenhas,
    então a produção é o acumulado do rebanho todo, ao lado do pH atual.
    """
    sensores = list(Sensor.objects.order_by("sen_id"))

    linhas = []
    for sensor in sensores:
        codigo = classificar_ph(sensor.sen_ph)
        linhas.append({
            "sensor": sensor,
            "ph": sensor.sen_ph,
            "situacao": codigo,
            "situacao_label": SITUACOES_PH[codigo][0],
        })

    leituras = [s.sen_ph for s in sensores if s.sen_ph is not None]
    media = sum(leituras) / len(leituras) if leituras else None

    alertas = Alerta.objects.filter(ale_campo="ph").aggregate(
        qtd=Count("ale_id"), menor=Min("ale_valor"), maior=Max("ale_valor"),
    )
    producao = _producao_rebanho()

    resumo = {
        "total_sensores": len(sensores),
        "media": media,
        "minima": min(leituras) if leituras else None,
        "maxima": max(leituras) if leituras else None,
        "situacao_media": classificar_ph(media),
        "fora_da_faixa": sum(1 for l in linhas if l["situacao"] in ("alto", "baixo")),
        "sem_leitura": sum(1 for l in linhas if l["situacao"] == "sem_dados"),
        "alertas_qtd": alertas["qtd"],
        "alertas_menor": alertas["menor"],
        "alertas_maior": alertas["maior"],
        "producao_qtd": producao["qtd"],
        "producao_total": producao["total"] or 0,
        "producao_media": producao["media"],
    }
    resumo["situacao_media_label"] = SITUACOES_PH[resumo["situacao_media"]][0]

    if situacao in SITUACOES_PH:
        linhas = [l for l in linhas if l["situacao"] == situacao]

    linhas.sort(key=lambda l: SITUACOES_PH[l["situacao"]][1])

    return linhas, resumo


# --------------------------------------------------------------------------
# THI — índice de temperatura e umidade (estresse térmico)
# --------------------------------------------------------------------------

# Limites inferiores (inclusivos) de cada nível de estresse térmico em vacas leiteiras.
THI_LIMITE_LEVE = 72.0
THI_LIMITE_MODERADO = 79.0
THI_LIMITE_SEVERO = 89.0

# código -> (rótulo, prioridade).
SITUACOES_THI = {
    "severo": ("Estresse severo", 0),
    "moderado": ("Estresse moderado", 1),
    "leve": ("Estresse leve", 2),
    "conforto": ("Conforto", 3),
    "sem_dados": ("Sem leitura", 4),
}
SITUACOES_THI_ESTRESSE = ("leve", "moderado", "severo")


def calcular_thi(temperatura, umidade):
    """THI (NRC, 1971) a partir da temperatura do ar (°C) e da umidade relativa (%).

    THI = (1,8·T + 32) − (0,55 − 0,0055·UR) · (1,8·T − 26)
    Devolve None se faltar qualquer uma das leituras. Arredonda em 1 casa para que o valor
    exibido e a classificação nunca discordem (ex.: 71,96 aparecendo como "72,0").
    """
    if temperatura is None or umidade is None:
        return None
    thi = (1.8 * temperatura + 32) - (0.55 - 0.0055 * umidade) * (1.8 * temperatura - 26)
    return round(thi, 1)


def classificar_thi(thi):
    """Devolve o código do nível de estresse térmico de um THI (None = sem leitura)."""
    if thi is None:
        return "sem_dados"
    if thi >= THI_LIMITE_SEVERO:
        return "severo"
    if thi >= THI_LIMITE_MODERADO:
        return "moderado"
    if thi >= THI_LIMITE_LEVE:
        return "leve"
    return "conforto"


def montar_relatorio_thi(situacao=None):
    """Monta as linhas (uma por sensor), o resumo do THI e a produção do rebanho.

    O THI de cada sensor usa a temperatura e a umidade lidas por ele. Mesma limitação dos
    relatórios de umidade e pH: os sensores não têm vínculo com as ordenhas, então a produção
    é o acumulado do rebanho todo, ao lado do THI atual.
    """
    sensores = list(Sensor.objects.order_by("sen_id"))

    linhas = []
    for sensor in sensores:
        thi = calcular_thi(sensor.sen_temperatura, sensor.sen_umidade)
        codigo = classificar_thi(thi)
        linhas.append({
            "sensor": sensor,
            "temperatura": sensor.sen_temperatura,
            "umidade": sensor.sen_umidade,
            "thi": thi,
            "situacao": codigo,
            "situacao_label": SITUACOES_THI[codigo][0],
        })

    valores = [l["thi"] for l in linhas if l["thi"] is not None]
    media = round(sum(valores) / len(valores), 1) if valores else None

    temperaturas = [s.sen_temperatura for s in sensores if s.sen_temperatura is not None]
    umidades = [s.sen_umidade for s in sensores if s.sen_umidade is not None]

    producao = _producao_rebanho()

    resumo = {
        "total_sensores": len(sensores),
        "media": media,
        "minima": min(valores) if valores else None,
        "maxima": max(valores) if valores else None,
        "situacao_media": classificar_thi(media),
        "temperatura_media": sum(temperaturas) / len(temperaturas) if temperaturas else None,
        "umidade_media": sum(umidades) / len(umidades) if umidades else None,
        "em_estresse": sum(1 for l in linhas if l["situacao"] in SITUACOES_THI_ESTRESSE),
        "sem_leitura": sum(1 for l in linhas if l["situacao"] == "sem_dados"),
        "producao_qtd": producao["qtd"],
        "producao_total": producao["total"] or 0,
        "producao_media": producao["media"],
    }
    resumo["situacao_media_label"] = SITUACOES_THI[resumo["situacao_media"]][0]

    if situacao in SITUACOES_THI:
        linhas = [l for l in linhas if l["situacao"] == situacao]

    linhas.sort(key=lambda l: SITUACOES_THI[l["situacao"]][1])

    return linhas, resumo


# --------------------------------------------------------------------------
# Visão Geral
# --------------------------------------------------------------------------

DIAS_GRAFICO = 7
LIMITE_ATENCAO = 6
LIMITE_ALERTAS = 6

# Ordem e rótulo dos segmentos da barra "situação do rebanho".
_ORDEM_SEGMENTOS = ("investigar", "temperatura", "producao", "ok", "sem_dados")

_UNIDADE_ALERTA = {"temperatura": " °C", "umidade": "%", "ph": ""}
_ROTULO_ALERTA = {"temperatura": "Temperatura", "umidade": "Umidade", "ph": "pH"}


def serie_diaria(totais, hoje, dias=DIAS_GRAFICO):
    """Monta a série dos últimos `dias` dias (do mais antigo ao de hoje).

    `totais` é um dict {date: litros}. Dias sem ordenha ficam com litros=None (e não 0),
    para o gráfico diferenciar "sem registro" de "produziu zero". A altura das barras é
    percentual em relação ao maior dia da janela.
    """
    datas = [hoje - timedelta(days=i) for i in range(dias - 1, -1, -1)]
    maior = max((totais[d] for d in datas if d in totais), default=0)

    serie = []
    for d in datas:
        litros = totais.get(d)
        pct = (litros / maior * 100) if litros is not None and maior else 0
        serie.append({"data": d, "litros": litros, "pct": round(pct, 1)})
    return serie


def _producao_por_dia(hoje, dias=DIAS_GRAFICO):
    inicio = timezone.make_aware(datetime.combine(hoje - timedelta(days=dias - 1), time.min))
    linhas = (
        Ordenha.objects
        .filter(ord_vac__vac_ativa=True, ord_data_hora__gte=inicio)
        .annotate(dia=TruncDate("ord_data_hora"))
        .values("dia")
        .annotate(total=Sum("ord_litros"))
    )
    return serie_diaria({l["dia"]: l["total"] or 0 for l in linhas}, hoje, dias)


def _segmentos_rebanho(linhas):
    """Contagem de vacas por situação, com percentual, na ordem do pior para o melhor."""
    total = len(linhas)
    segmentos = []
    for codigo in _ORDEM_SEGMENTOS:
        qtd = sum(1 for l in linhas if l["situacao"] == codigo)
        if qtd:
            segmentos.append({
                "codigo": codigo,
                "label": SITUACOES[codigo][0],
                "qtd": qtd,
                "pct": round(qtd / total * 100, 1),
            })
    return segmentos


def montar_visao_geral():
    """Reúne os dados da tela inicial, reaproveitando as regras dos relatórios."""
    hoje = timezone.localdate()

    linhas, resumo = montar_relatorio()
    _, umidade = montar_relatorio_umidade()
    _, ph = montar_relatorio_ph()

    producao = _producao_por_dia(hoje)
    litros_periodo = sum(d["litros"] or 0 for d in producao)

    desde = timezone.now() - timedelta(days=DIAS_GRAFICO)
    alertas = list(
        Alerta.objects
        .order_by(F("ale_data_hora").desc(nulls_last=True), "-ale_id")[:LIMITE_ALERTAS]
    )
    agora = timezone.now()
    for alerta in alertas:
        alerta.rotulo = _ROTULO_ALERTA.get(alerta.ale_campo, alerta.ale_campo.capitalize())
        alerta.unidade = _UNIDADE_ALERTA.get(alerta.ale_campo, "")
        # depth=1: só a maior unidade ("2 dias", "5 horas"), sem "2 dias, 7 horas".
        alerta.ha = timesince(alerta.ale_data_hora, agora, depth=1) if alerta.ale_data_hora else None
    alertas_semana = Alerta.objects.filter(ale_data_hora__gte=desde).count()

    atencao = [l for l in linhas if l["situacao"] in SITUACOES_EM_ATENCAO]

    return {
        "resumo": resumo,
        "umidade": umidade,
        "ph": ph,
        "producao": producao,
        "litros_periodo": litros_periodo,
        "dias_grafico": DIAS_GRAFICO,
        "segmentos": _segmentos_rebanho(linhas),
        "atencao": atencao[:LIMITE_ATENCAO],
        "atencao_total": len(atencao),
        "alertas": alertas,
        "alertas_semana": alertas_semana,
    }
