"""Rotas do Painel Administrativo da Conexão Comunitária."""

from django.urls import path

from painel import views

app_name = "painel"

urlpatterns = [
    path("entrar/", views.PainelLoginView.as_view(), name="login"),
    path("sair/", views.PainelLogoutView.as_view(), name="logout"),
    path("", views.dashboard, name="dashboard"),
    # Entidades
    path("entidades/", views.entidades_lista, name="entidades_lista"),
    path("entidades/nova/", views.entidade_criar, name="entidade_criar"),
    path("entidades/<int:pk>/editar/", views.entidade_editar, name="entidade_editar"),
    path(
        "entidades/<int:pk>/alternar-status/",
        views.entidade_alternar_status,
        name="entidade_alternar_status",
    ),
    # Locais
    path("locais/", views.locais_lista, name="locais_lista"),
    path("locais/novo/", views.local_criar, name="local_criar"),
    path("locais/<int:pk>/editar/", views.local_editar, name="local_editar"),
    path(
        "locais/<int:pk>/alternar-status/",
        views.local_alternar_status,
        name="local_alternar_status",
    ),
    # Agendas e Calendário de Planejamento
    path("calendario/", views.calendario_planejamento, name="calendario_planejamento"),
    path("agendas/", views.agendas_lista, name="agendas_lista"),
    path("agendas/nova/", views.agenda_criar, name="agenda_criar"),
    path("agendas/<int:pk>/editar/", views.agenda_editar, name="agenda_editar"),
    path(
        "agendas/<int:pk>/alternar-status/",
        views.agenda_alternar_status,
        name="agenda_alternar_status",
    ),
    path("agendas/<int:pk>/excluir/", views.agenda_excluir, name="agenda_excluir"),
    path(
        "agendas/verificar-sobreposicao/",
        views.verificar_sobreposicao_htmx,
        name="verificar_sobreposicao_htmx",
    ),
]
