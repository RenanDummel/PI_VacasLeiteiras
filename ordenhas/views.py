from datetime import date, timedelta

from django.contrib import messages
from django.shortcuts import redirect, render
from django.template.defaultfilters import floatformat
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from contas.decorators import login_required

from . import services


def _dia(valor):
    """Dia escolhido em ?dia= (AAAA-MM-DD). Inválido ou no futuro vira hoje."""
    hoje = timezone.localdate()
    try:
        return min(date.fromisoformat(valor or ""), hoje)
    except ValueError:
        return hoje


def _url_do_dia(dia):
    return f"{reverse('ordenhas:index')}?dia={dia.isoformat()}"


def _litros(valor):
    return "sem litros" if valor is None else f"{floatformat(valor, 1)} L"


def _vacas(qtd):
    return f"{qtd} vaca{'s' if qtd != 1 else ''}"


def _tela(request, dia, *, vacas=None, digitado=None, erros=None, data=None, hora=None):
    """Renderiza a tela; no erro, `digitado`/`data`/`hora` devolvem ao formulário o que a pessoa preencheu."""
    vacas = vacas if vacas is not None else list(services.vacas_para_lancamento())
    digitado, erros = digitado or {}, erros or {}
    hoje = timezone.localdate()
    ordenhas, resumo = services.ordenhas_do_dia(dia)

    return render(request, "ordenhas/index.html", {
        "pagina_ativa": "ordenha",
        "linhas": [
            {"vaca": v, "valor": digitado.get(v.vac_id, ""), "erro": erros.get(v.vac_id)}
            for v in vacas
        ],
        "data": data if data is not None else dia.isoformat(),
        "hora": hora if hora is not None else timezone.localtime().strftime("%H:%M"),
        "hoje": hoje,
        "dia": dia,
        "dia_anterior": dia - timedelta(days=1),
        "dia_seguinte": dia + timedelta(days=1) if dia < hoje else None,
        "ordenhas": ordenhas,
        "resumo": resumo,
        "litros_max": services.LITROS_MAX,
    })


@login_required
def index(request):
    return _tela(request, _dia(request.GET.get("dia")))


@login_required
@require_POST
def lancar(request):
    vacas = list(services.vacas_para_lancamento())
    data_hora, registros, erro, erros = services.validar_lancamento(request.POST, vacas)

    if erro or erros:
        if erro:
            messages.error(request, erro)
        if erros:
            messages.error(request, f"Confira os litros destacados ({_vacas(len(erros))}). Nada foi salvo.")
        return _tela(
            request, _dia(request.POST.get("data")), vacas=vacas, erros=erros,
            digitado={v.vac_id: request.POST.get(f"litros_{v.vac_id}", "") for v in vacas},
            data=request.POST.get("data", ""), hora=request.POST.get("hora", ""),
        )

    gravadas, repetidas = services.salvar(registros, data_hora)
    quando = f"{data_hora:%d/%m} às {data_hora:%H:%M}"
    if gravadas:
        total = sum(litros for _, litros in gravadas)
        messages.success(request, f"Ordenha de {quando} salva: {_vacas(len(gravadas))}, {_litros(total)}.")
    if repetidas:
        nomes = ", ".join(str(v) for v, _ in repetidas)
        messages.warning(request, f"Já havia ordenha de {quando} para: {nomes}. Esses valores não foram lançados de novo.")
    return redirect(_url_do_dia(data_hora.date()))


@login_required
@require_POST
def excluir(request, ord_id):
    try:
        ordenha = services.excluir(ord_id)
    except services.ErroOrdenha as exc:
        messages.error(request, str(exc))
    else:
        quando = ""
        if ordenha.ord_data_hora:
            quando = f" de {timezone.localtime(ordenha.ord_data_hora):%d/%m às %H:%M}"
        messages.success(request, f"Ordenha{quando} de {ordenha.ord_vac} ({_litros(ordenha.ord_litros)}) excluída.")

    # Volta para o dia que estava aberto.
    destino = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect("ordenhas:index")
