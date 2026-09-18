from django.shortcuts import render

# Protótipo visual: nenhum dado é salvo. As raças do select vêm fixas no
# template, simulando o que hoje seria uma consulta à tabela "raca".


def cadastrar_vaca(request):
    return render(request, "rebanho/cadastrar_vaca.html", {"pagina_ativa": "rebanho"})
