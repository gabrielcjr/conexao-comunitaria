"""Rotas públicas da Conexão Comunitária."""

from django.urls import path

from rede import views

app_name = "rede"

urlpatterns = [
    path("", views.home, name="home"),
    path("healthz/", views.healthz, name="healthz"),
    path("mapa/", views.mapa_cobertura, name="mapa"),
    path("api/mapa/locais/", views.api_mapa_locais, name="api_mapa_locais"),
    path("agendas/", views.grade_agendas, name="agendas"),
    path("entidades/", views.lista_entidades, name="entidades"),
    path("entidades/<slug:slug>/", views.detalhe_entidade, name="detalhe_entidade"),
    path("locais/<slug:slug>/", views.detalhe_local, name="detalhe_local"),
    path("sobre/", views.sobre_lgpd, name="sobre"),
]
