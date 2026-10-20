from datetime import date

from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from contas.decorators import login_required

from .models import Colar, Raca, Vaca


@login_required
def consultar_vaca(request):
    vacas = (
        Vaca.objects
        .select_related("vac_rac")
        .prefetch_related("colares")
        .order_by("vac_nome")
    )

    nome = request.GET.get("nome", "").strip()
    raca = request.GET.get("raca", "")
    status = request.GET.get("status", "")

    if nome:
        vacas = vacas.filter(vac_nome__icontains=nome)
    if raca.isdigit():
        vacas = vacas.filter(vac_rac_id=int(raca))
    if status == "ativa":
        vacas = vacas.filter(vac_ativa=True)
    elif status == "inativa":
        vacas = vacas.filter(vac_ativa=False)

    return render(request, "rebanho/consultar_vaca.html", {
        "pagina_ativa": "rebanho",
        "vacas": vacas,
        "racas": Raca.objects.order_by("rac_nome"),
    })


@login_required
def cadastrar_vaca(request):
    contexto = {
        "pagina_ativa": "rebanho",
        "racas": Raca.objects.order_by("rac_nome"),
        # Só aparecem coleiras que ainda não estão vinculadas a uma vaca.
        "coleiras": Colar.objects.filter(col_vac__isnull=True).order_by("col_id"),
        "erros": [],
        "dados": {},
    }

    if request.method == "POST":
        nome = request.POST.get("nome", "").strip()
        data_str = request.POST.get("data_nascimento", "")
        raca_id = request.POST.get("raca", "")
        coleira_id = request.POST.get("coleira", "")
        erros = []

        if not nome:
            erros.append("Informe o nome da vaca.")

        nascimento = None
        if data_str:
            try:
                nascimento = date.fromisoformat(data_str)
            except ValueError:
                erros.append("Data de nascimento inválida.")
            else:
                if nascimento > date.today():
                    erros.append("A data de nascimento não pode ser no futuro.")

        raca = Raca.objects.filter(pk=raca_id).first() if raca_id.isdigit() else None
        if raca is None:
            erros.append("Selecione uma raça.")

        if not erros:
            try:
                with transaction.atomic():
                    vaca = Vaca.objects.create(
                        vac_nome=nome,
                        vac_nascimento=nascimento,
                        vac_rac=raca,
                        vac_ativa=True,
                    )
                    if coleira_id:
                        vinculadas = Colar.objects.filter(
                            pk=coleira_id, col_vac__isnull=True
                        ).update(col_vac=vaca)
                        if not vinculadas:
                            raise ValueError("Coleira indisponível")
            except ValueError:
                erros.append("A coleira selecionada não está disponível.")
            else:
                return redirect("rebanho:consultar_vaca")

        contexto["erros"] = erros
        contexto["dados"] = request.POST

    return render(request, "rebanho/cadastrar_vaca.html", contexto)


@login_required
@require_POST
def alterar_status(request, vac_id):
    vaca = get_object_or_404(Vaca, pk=vac_id)
    vaca.vac_ativa = not vaca.vac_ativa
    vaca.save(update_fields=["vac_ativa"])

    # Volta para a lista mantendo os filtros que estavam aplicados.
    destino = request.POST.get("next", "")
    if url_has_allowed_host_and_scheme(destino, allowed_hosts={request.get_host()}):
        return redirect(destino)
    return redirect("rebanho:consultar_vaca")