from django.shortcuts import render
from django.template import loader

from django.http import HttpResponse


def index(request):
    template = loader.get_template("relatorios/index.html")
    context = {}
    return HttpResponse(template.render(context, template))

def temperatura():
    return HttpResponse("Relatório de temperatura.")

def umidade():
    return HttpResponse("Relatório de umidade.")

def temperatura_corporal():
    return HttpResponse("Relatório de temperatura corporal.")

def localizacao():
    return HttpResponse("Relatório de localização.")

def ph():
    return HttpResponse("Relatório de pH da água.")

def thi():
    return HttpResponse("Relatório THI.")