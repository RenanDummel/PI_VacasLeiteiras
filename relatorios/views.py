from django.shortcuts import render

from django.http import HttpResponse

from contas.decorators import login_required


@login_required
def index(request):
    return render(request, "relatorios/index.html", {"pagina_ativa": "relatorios"})

@login_required
def temperatura(request):
    return HttpResponse("Relatório de temperatura.")

@login_required
def umidade(request):
    return HttpResponse("Relatório de umidade.")

@login_required
def temperatura_corporal(request):
    return HttpResponse("Relatório de temperatura corporal.")

@login_required
def localizacao(request):
    return HttpResponse("Relatório de localização.")

@login_required
def ph(request):
    return HttpResponse("Relatório de pH da água.")

@login_required
def thi(request):
    return HttpResponse("Relatório THI.")