from django.shortcuts import render

from contas.decorators import login_required

# Protótipo visual: nenhum dado é salvo. As raças do select vêm fixas no
# template, simulando o que hoje seria uma consulta à tabela "raca".

def consultar_vaca(request):
    return render(request, "rebanho/consultar_vaca.html", {"pagina_ativa": "rebanho"})

@login_required
def cadastrar_vaca(request):
    return render(request, "rebanho/cadastrar_vaca.html", {"pagina_ativa": "rebanho"})
