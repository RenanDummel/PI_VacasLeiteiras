from django.shortcuts import render

# Protótipo visual: nenhum dado real é consultado ainda.
# `pagina_ativa` só serve para a sidebar saber qual item destacar.


def visao_geral(request):
    return render(request, "dashboard/visao_geral.html", {"pagina_ativa": "visao_geral"})
