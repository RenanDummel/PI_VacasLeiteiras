from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from contas.decorators import login_required
from rebanho.models import Raca

from . import exportacao, services
from .pdf import gerar_pdf


@login_required
def index(request):
    return render(request, "relatorios/index.html", {"pagina_ativa": "relatorios"})


def _pdf_response(relatorio, nome):
    """Devolve o PDF como download, com a data no nome do arquivo."""
    resposta = HttpResponse(gerar_pdf(relatorio), content_type="application/pdf")
    arquivo = f"{nome}-{timezone.localdate():%Y-%m-%d}.pdf"
    resposta["Content-Disposition"] = f'attachment; filename="{arquivo}"'
    return resposta


def _ctx_producao_temperatura(request):
    raca = request.GET.get("raca", "")

    linhas, resumo = services.montar_relatorio(
        raca_id=int(raca) if raca.isdigit() else None,
        situacao=request.GET.get("situacao", ""),
    )

    return {
        "pagina_ativa": "relatorios",
        "linhas": linhas,
        "resumo": resumo,
        "racas": Raca.objects.order_by("rac_nome"),
        "situacoes": [(codigo, nome) for codigo, (nome, _) in services.SITUACOES.items()],
        "filtro_raca": raca,
        "filtro_situacao": request.GET.get("situacao", ""),
        "temp_min": services.TEMP_MIN_NORMAL,
        "temp_max": services.TEMP_MAX_NORMAL,
        "fracao_baixa": int(services.FRACAO_PRODUCAO_BAIXA * 100),
    }


@login_required
def producao_temperatura(request):
    return render(request, "relatorios/producao_temperatura.html", _ctx_producao_temperatura(request))


@login_required
def producao_temperatura_pdf(request):
    relatorio = exportacao.producao_temperatura(_ctx_producao_temperatura(request))
    return _pdf_response(relatorio, "relatorio-producao-temperatura")


def _ctx_umidade(request):
    situacao = request.GET.get("situacao", "")

    linhas, resumo = services.montar_relatorio_umidade(situacao=situacao)

    return {
        "pagina_ativa": "relatorios",
        "linhas": linhas,
        "resumo": resumo,
        "situacoes": [(codigo, nome) for codigo, (nome, _) in services.SITUACOES_UMIDADE.items()],
        "filtro_situacao": situacao,
        "umidade_min": services.UMIDADE_MIN_IDEAL,
        "umidade_max": services.UMIDADE_MAX_IDEAL,
    }


@login_required
def umidade(request):
    return render(request, "relatorios/umidade.html", _ctx_umidade(request))


@login_required
def umidade_pdf(request):
    return _pdf_response(exportacao.umidade(_ctx_umidade(request)), "relatorio-umidade")


def _ctx_ph(request):
    situacao = request.GET.get("situacao", "")

    linhas, resumo = services.montar_relatorio_ph(situacao=situacao)

    return {
        "pagina_ativa": "relatorios",
        "linhas": linhas,
        "resumo": resumo,
        "situacoes": [(codigo, nome) for codigo, (nome, _) in services.SITUACOES_PH.items()],
        "filtro_situacao": situacao,
        "ph_min": services.PH_MIN_IDEAL,
        "ph_max": services.PH_MAX_IDEAL,
    }


@login_required
def ph(request):
    return render(request, "relatorios/ph.html", _ctx_ph(request))


@login_required
def ph_pdf(request):
    return _pdf_response(exportacao.ph(_ctx_ph(request)), "relatorio-ph")


def _ctx_thi(request):
    situacao = request.GET.get("situacao", "")

    linhas, resumo = services.montar_relatorio_thi(situacao=situacao)

    return {
        "pagina_ativa": "relatorios",
        "linhas": linhas,
        "resumo": resumo,
        "situacoes": [(codigo, nome) for codigo, (nome, _) in services.SITUACOES_THI.items()],
        "filtro_situacao": situacao,
        "thi_leve": services.THI_LIMITE_LEVE,
        "thi_moderado": services.THI_LIMITE_MODERADO,
        "thi_severo": services.THI_LIMITE_SEVERO,
    }


@login_required
def thi(request):
    return render(request, "relatorios/thi.html", _ctx_thi(request))


@login_required
def thi_pdf(request):
    return _pdf_response(exportacao.thi(_ctx_thi(request)), "relatorio-thi")
