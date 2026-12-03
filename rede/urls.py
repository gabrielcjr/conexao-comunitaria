"""Rotas públicas da Conexão Comunitária."""

from django.urls import path

from rede import views

app_name = "rede"

urlpatterns = [
    path("", views.home, name="home"),
    path("healthz/", views.healthz, name="healthz"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("manifest.webmanifest", views.pwa_manifest, name="pwa_manifest"),
    path("sw.js", views.pwa_service_worker, name="pwa_service_worker"),
    path("busca/", views.busca_global, name="busca"),
    path("mapa/", views.mapa_cobertura, name="mapa"),
    path("api/mapa/locais/", views.api_mapa_locais, name="api_mapa_locais"),
    path("agendas/", views.grade_agendas, name="agendas"),
    path("agendas/calendario/", views.calendario_semanal, name="calendario"),
    path("agendas/calendario.ics", views.ical_geral, name="ical_geral"),
    path(
        "agendas/acao/<int:pk>/detalhe/",
        views.detalhe_acao_modal,
        name="detalhe_acao_modal",
    ),
    path("entidades/", views.lista_entidades, name="entidades"),
    path("entidades/<slug:slug>/", views.detalhe_entidade, name="detalhe_entidade"),
    path(
        "entidades/<slug:slug>/agenda.ics",
        views.ical_entidade,
        name="ical_entidade",
    ),
    path("locais/<slug:slug>/", views.detalhe_local, name="detalhe_local"),
    path("locais/<slug:slug>/agenda.ics", views.ical_local, name="ical_local"),
    path("sobre/", views.sobre_lgpd, name="sobre"),
]
