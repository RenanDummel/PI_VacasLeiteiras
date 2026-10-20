from django.urls import path

from . import views

app_name = "relatorios"

urlpatterns = [
    path("", views.index, name="index"),
    path("producao-temperatura/", views.producao_temperatura, name="producao_temperatura"),
    path("temperatura/", views.temperatura, name="temperatura"),
    path("umidade/", views.umidade, name="umidade"),
    path("temperatura_corporal/", views.temperatura_corporal, name="temperatura_corporal"),
    path("localizacao/", views.localizacao, name="localizacao"),
    path("ph/", views.ph, name="ph"),
    path("thi/", views.thi, name="thi"),
]