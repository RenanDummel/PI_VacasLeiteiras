from django.urls import path

from . import views

app_name = "relatorios"

urlpatterns = [
    path("", views.index, name="index"),
    path("producao-temperatura/", views.producao_temperatura, name="producao_temperatura"),
    path("producao-temperatura/pdf/", views.producao_temperatura_pdf, name="producao_temperatura_pdf"),
    path("umidade/", views.umidade, name="umidade"),
    path("umidade/pdf/", views.umidade_pdf, name="umidade_pdf"),
    path("ph/", views.ph, name="ph"),
    path("ph/pdf/", views.ph_pdf, name="ph_pdf"),
    path("thi/", views.thi, name="thi"),
    path("thi/pdf/", views.thi_pdf, name="thi_pdf"),
]
