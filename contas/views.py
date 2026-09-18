from django.shortcuts import render

# Protótipo visual: as views apenas renderizam os templates.
# Nenhuma autenticação real é feita aqui — os formulários não são processados ainda.


def login_view(request):
    return render(request, "contas/login.html")


def cadastro_view(request):
    # Opções do select "Cargo / Permissão" ficam no template por enquanto;
    # migram para o model/form quando a camada de dados existir.
    return render(request, "contas/cadastro.html")
