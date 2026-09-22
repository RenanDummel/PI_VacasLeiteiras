from django.shortcuts import render

from contas.decorators import login_required

# Protótipo visual: nenhuma configuração é salva ainda.


@login_required
def index(request):
    return render(request, "configuracoes/index.html", {"pagina_ativa": "configuracoes"})
