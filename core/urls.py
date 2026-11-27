from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("contas.urls")),  # "/" = login
    path("dashboard/", include("dashboard.urls")),
    path("rebanho/", include("rebanho.urls")),
    path("colares/", include("colares.urls")),
    path("ordenha/", include("ordenhas.urls")),
    path("relatorios/", include("relatorios.urls")),
    path("usuarios/", include("usuarios.urls")),
    path("configuracoes/", include("configuracoes.urls")),
    path("admin/", admin.site.urls),
]
