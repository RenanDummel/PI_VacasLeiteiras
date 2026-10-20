from django.shortcuts import render

from contas.decorators import login_required
from relatorios import services


@login_required
def visao_geral(request):
    # `pagina_ativa` só serve para a sidebar saber qual item destacar.
    contexto = {"pagina_ativa": "visao_geral", **services.montar_visao_geral()}
    return render(request, "dashboard/visao_geral.html", contexto)
