from django.shortcuts import render

from django.http import HttpResponse

from contas.decorators import login_required
from rebanho.models import Raca

from . import services


@login_required
def index(request):
    return render(request, "relatorios/index.html", {"pagina_ativa": "relatorios"})


@login_required
def producao_temperatura(request):
    raca = request.GET.get("raca", "")

    linhas, resumo = services.montar_relatorio(
        raca_id=int(raca) if raca.isdigit() else None,
        situacao=request.GET.get("situacao", ""),
    )

    return render(request, "relatorios/producao_temperatura.html", {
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
    })


@login_required
def temperatura(request):
    return HttpResponse("Relatório de temperatura.")

@login_required
def umidade(request):
    situacao = request.GET.get("situacao", "")

    linhas, resumo = services.montar_relatorio_umidade(situacao=situacao)

    return render(request, "relatorios/umidade.html", {
        "pagina_ativa": "relatorios",
        "linhas": linhas,
        "resumo": resumo,
        "situacoes": [(codigo, nome) for codigo, (nome, _) in services.SITUACOES_UMIDADE.items()],
        "filtro_situacao": situacao,
        "umidade_min": services.UMIDADE_MIN_IDEAL,
        "umidade_max": services.UMIDADE_MAX_IDEAL,
    })

@login_required
def temperatura_corporal(request):
    return HttpResponse("Relatório de temperatura corporal.")

@login_required
def localizacao(request):
    return HttpResponse("Relatório de localização.")

@login_required
def ph(request):
    situacao = request.GET.get("situacao", "")

    linhas, resumo = services.montar_relatorio_ph(situacao=situacao)

    return render(request, "relatorios/ph.html", {
        "pagina_ativa": "relatorios",
        "linhas": linhas,
        "resumo": resumo,
        "situacoes": [(codigo, nome) for codigo, (nome, _) in services.SITUACOES_PH.items()],
        "filtro_situacao": situacao,
        "ph_min": services.PH_MIN_IDEAL,
        "ph_max": services.PH_MAX_IDEAL,
    })

@login_required
def thi(request):
    return HttpResponse("Relatório THI.")