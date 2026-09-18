from django.urls import path

from . import views

app_name = "rebanho"

urlpatterns = [
    path("", views.cadastrar_vaca, name="cadastrar_vaca"),
]
