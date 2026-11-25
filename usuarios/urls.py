from django.urls import path

from . import views

app_name = "usuarios"

urlpatterns = [
    path("", views.index, name="index"),
    path("novo/", views.criar, name="criar"),
    path("<uuid:user_id>/", views.editar, name="editar"),
    path("<uuid:user_id>/salvar/", views.salvar, name="salvar"),
    path("<uuid:user_id>/senha/", views.redefinir_senha, name="redefinir_senha"),
    path("<uuid:user_id>/excluir/", views.excluir, name="excluir"),
]
