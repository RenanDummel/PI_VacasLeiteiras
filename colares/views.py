from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from contas.decorators import login_required

from . import services


def _voltar(request):
    """Volta para a lista mantendo os filtros que estavam aplicados."""
    destino = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect("colares:index")


def _codigo(coleira_id):
    return f"COL-{int(coleira_id):04d}"


@login_required
def index(request):
    vinculo = request.GET.get("vinculo", "")
    leitura = request.GET.get("leitura", "")

    linhas, resumo = services.montar_lista(vinculo=vinculo, leitura=leitura)

    return render(request, "colares/index.html", {
        "pagina_ativa": "colares",
        "linhas": linhas,
        "resumo": resumo,
        "vacas_livres": list(services.vacas_sem_coleira()),
        "vinculos": services.VINCULOS.items(),
        "leituras": services.SITUACOES_LEITURA.items(),
        "filtro_vinculo": vinculo,
        "filtro_leitura": leitura,
        "limite_minutos": int(services.LIMITE_LEITURA.total_seconds() // 60),
    })


@login_required
@require_POST
def criar(request):
    colar = services.criar_coleira()
    vaca_id = request.POST.get("vaca", "")

    if vaca_id.isdigit():
        try:
            vaca = services.vincular(colar.col_id, int(vaca_id))
        except services.ErroColar as exc:
            messages.warning(request, f"{_codigo(colar.col_id)} foi cadastrada, mas não vinculada: {exc}")
        else:
            messages.success(request, f"{_codigo(colar.col_id)} cadastrada e vinculada a {vaca}.")
    else:
        messages.success(request, f"{_codigo(colar.col_id)} cadastrada.")
    return _voltar(request)


@login_required
@require_POST
def vincular(request, col_id):
    vaca_id = request.POST.get("vaca", "")
    if not vaca_id.isdigit():
        messages.error(request, "Selecione uma vaca para vincular.")
        return _voltar(request)

    try:
        vaca = services.vincular(col_id, int(vaca_id))
    except services.ErroColar as exc:
        messages.error(request, str(exc))
    else:
        messages.success(request, f"{_codigo(col_id)} vinculada a {vaca}.")
    return _voltar(request)


@login_required
@require_POST
def desvincular(request, col_id):
    try:
        vaca = services.desvincular(col_id)
    except services.ErroColar as exc:
        messages.error(request, str(exc))
    else:
        if vaca is None:
            messages.info(request, f"{_codigo(col_id)} já estava sem vaca.")
        else:
            messages.success(request, f"{_codigo(col_id)} desvinculada de {vaca}.")
    return _voltar(request)
