from django.shortcuts import render

from contas.decorators import login_required

# Protótipo visual: nenhum dado real é consultado ainda.
# `pagina_ativa` só serve para a sidebar saber qual item destacar.


@login_required
def visao_geral(request):
    return render(request, "dashboard/visao_geral.html", {"pagina_ativa": "visao_geral"})
