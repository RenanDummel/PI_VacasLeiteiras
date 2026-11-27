from django.urls import path

from . import views

app_name = "ordenhas"

urlpatterns = [
    path("", views.index, name="index"),
    path("lancar/", views.lancar, name="lancar"),
    path("<int:ord_id>/excluir/", views.excluir, name="excluir"),
]
