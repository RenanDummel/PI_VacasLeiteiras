from django.shortcuts import render
from django.template import loader

from django.http import HttpResponse


def index(request):
    template = loader.get_template("relatorios/index.html")
    context = {}
    return HttpResponse(template.render(context, template))

def temperatura(request):
    return HttpResponse("Relatório de temperatura.")

def umidade(request):
    return HttpResponse("Relatório de umidade.")

def temperatura_corporal(request):
    return HttpResponse("Relatório de temperatura corporal.")

def localizacao(request):
    return HttpResponse("Relatório de localização.")

def ph(request):
    return HttpResponse("Relatório de pH da água.")

def thi(request):
    return HttpResponse("Relatório THI.")