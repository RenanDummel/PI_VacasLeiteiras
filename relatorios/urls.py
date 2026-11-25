from django.urls import path

from . import views

app_name = "relatorios"

urlpatterns = [
    path("", views.index, name="index"),
    path("producao-temperatura/", views.producao_temperatura, name="producao_temperatura"),
    path("producao-temperatura/pdf/", views.producao_temperatura_pdf, name="producao_temperatura_pdf"),
    path("temperatura/", views.temperatura, name="temperatura"),
    path("umidade/", views.umidade, name="umidade"),
    path("umidade/pdf/", views.umidade_pdf, name="umidade_pdf"),
    path("temperatura_corporal/", views.temperatura_corporal, name="temperatura_corporal"),
    path("ph/", views.ph, name="ph"),
    path("ph/pdf/", views.ph_pdf, name="ph_pdf"),
    path("thi/", views.thi, name="thi"),
]