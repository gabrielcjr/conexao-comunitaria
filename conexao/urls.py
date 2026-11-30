"""Configuração principal de URLs do projeto Conexão Comunitária."""

from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "Conexão Comunitária — Administração"
admin.site.site_title = "Administração · Conexão Comunitária"
admin.site.index_title = "Gestão de Entidades, Locais e Agendas (Feira de Santana)"
admin.site.empty_value_display = "—"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("painel/", include("painel.urls", namespace="painel")),
    path("", include("rede.urls", namespace="rede")),
]
