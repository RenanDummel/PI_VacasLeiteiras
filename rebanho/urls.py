from django.urls import path

from . import views

app_name = "rebanho"

urlpatterns = [
    path("", views.consultar_vaca, name="consultar_vaca"),
    path("cadastrar/", views.cadastrar_vaca, name="cadastrar_vaca"),
]
