from django.urls import path

from . import views

app_name = "configuracoes"

urlpatterns = [
    path("", views.index, name="index"),
    path("perfil/", views.salvar_perfil, name="salvar_perfil"),
    path("senha/", views.alterar_senha, name="alterar_senha"),
    path("excluir-conta/", views.excluir_conta, name="excluir_conta"),
]
