from django.urls import path

from . import views

app_name = "colares"

urlpatterns = [
    path("", views.index, name="index"),
    path("nova/", views.criar, name="criar"),
    path("<int:col_id>/vincular/", views.vincular, name="vincular"),
    path("<int:col_id>/desvincular/", views.desvincular, name="desvincular"),
]
