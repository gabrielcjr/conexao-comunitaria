"""
Testes críticos de segurança/controle de acesso, API do mapa interativo,
endpoint HTMX de alerta ao vivo, healthcheck e comando seed_feira.
"""

import pytest
from django.core.management import call_command
from django.urls import reverse

from rede.models import AgendaAcao, Entidade, LocalAtuacao


@pytest.mark.django_db
class TestControleAcessoEPaginasPublicas:
    def test_rotas_publicas_acessiveis_para_todos(
        self,
        client,
        entidade_sopao,
        local_upa,
        local_comunidade_desassistida,
        agenda_upa_terca_noite,
    ):
        rotas = [
            reverse("rede:home"),
            reverse("rede:healthz"),
            reverse("rede:mapa"),
            reverse("rede:api_mapa_locais"),
            reverse("rede:agendas"),
            reverse("rede:entidades"),
            reverse("rede:detalhe_entidade", args=[entidade_sopao.slug]),
            reverse("rede:detalhe_local", args=[local_upa.slug]),
            reverse("rede:sobre"),
        ]
        for url in rotas:
            resp = client.get(url)
            assert resp.status_code == 200, f"Falha ao acessar rota pública {url}"

    def test_visitante_anonimo_nao_acessa_nem_altera_dados_no_painel(
        self, client, entidade_sopao, local_upa, agenda_upa_terca_noite
    ):
        urls_get = [
            reverse("painel:dashboard"),
            reverse("painel:entidades_lista"),
            reverse("painel:entidade_criar"),
            reverse("painel:locais_lista"),
            reverse("painel:local_criar"),
            reverse("painel:agendas_lista"),
            reverse("painel:agenda_criar"),
        ]
        for url in urls_get:
            resp = client.get(url)
            assert resp.status_code == 302
            assert "/painel/entrar/" in resp["Location"]

        # Tentativa anônima de exclusão ou criação via POST é bloqueada
        resp_del = client.post(
            reverse("painel:agenda_excluir", args=[agenda_upa_terca_noite.pk])
        )
        assert resp_del.status_code == 302
        assert AgendaAcao.objects.filter(pk=agenda_upa_terca_noite.pk).exists()

    def test_usuario_autenticado_sem_permissao_staff_recebe_403(
        self, client, usuario_comum
    ):
        client.force_login(usuario_comum)
        resp_dash = client.get(reverse("painel:dashboard"))
        assert resp_dash.status_code == 403

        resp_post = client.post(
            reverse("painel:entidade_criar"),
            data={"nome": "Tentativa Não Autorizada", "itens_fornecidos": "Sopa"},
        )
        assert resp_post.status_code == 403
        assert not Entidade.objects.filter(nome="Tentativa Não Autorizada").exists()


@pytest.mark.django_db
class TestApiMapaHtmxESeed:
    def test_api_mapa_filtra_locais_assistidos_desassistidos_e_unidades_saude(
        self,
        client,
        local_upa,
        local_comunidade_desassistida,
        agenda_upa_terca_noite,
    ):
        # Todos os locais ativos
        resp_todos = client.get(reverse("rede:api_mapa_locais")).json()
        assert resp_todos["total"] == 2
        assert resp_todos["resumo"]["ASSISTIDO"] == 1
        assert resp_todos["resumo"]["DESASSISTIDO"] == 1

        # Filtro por locais que precisam de assistência
        resp_desassistidos = client.get(
            reverse("rede:api_mapa_locais"), {"status": "DESASSISTIDO"}
        ).json()
        assert resp_desassistidos["total"] == 1
        assert (
            resp_desassistidos["locais"][0]["nome"]
            == local_comunidade_desassistida.nome
        )

        # Filtro exclusivo para UPAs e Hospitais Públicos
        resp_saude = client.get(
            reverse("rede:api_mapa_locais"), {"unidades_saude": "1"}
        ).json()
        assert resp_saude["total"] == 1
        assert resp_saude["locais"][0]["nome"] == local_upa.nome

    def test_htmx_preview_alerta_sobreposicao_em_tempo_real(
        self,
        client_admin,
        entidade_sopao,
        entidade_mingau,
        local_upa,
        local_comunidade_desassistida,
        agenda_upa_terca_noite,
    ):
        resp = client_admin.post(
            reverse("painel:verificar_sobreposicao_htmx"),
            data={
                "entidade": entidade_mingau.id,
                "locais": [local_upa.id],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.TERCA,
                "turno": AgendaAcao.Turno.NOITE,
            },
        )
        assert resp.status_code == 200
        conteudo = resp.content.decode("utf-8")
        assert "Alerta Solidário" in conteudo
        assert entidade_sopao.nome in conteudo
        assert local_comunidade_desassistida.nome in conteudo

    def test_comando_seed_feira_idempotente_e_refresh(self):
        call_command("seed_feira")
        qtd_entidades = Entidade.objects.count()
        qtd_locais = LocalAtuacao.objects.count()
        qtd_agendas = AgendaAcao.objects.count()
        assert qtd_entidades >= 4
        assert qtd_locais >= 8
        assert qtd_agendas >= 7

        # Segunda execução sem duplicar registros
        call_command("seed_feira")
        assert Entidade.objects.count() == qtd_entidades
        assert LocalAtuacao.objects.count() == qtd_locais

        # Refresh recria de forma limpa
        call_command("seed_feira", "--refresh")
        assert Entidade.objects.count() == qtd_entidades

    def test_carto_tile_url_injeta_chave_via_variavel_de_ambiente(
        self, client, settings
    ):
        settings.CARTO_API_KEY = "chave-ficticia-de-teste"
        resp = client.get(reverse("rede:mapa"))
        assert resp.status_code == 200
        html = resp.content.decode("utf-8")
        assert "?key=chave-ficticia-de-teste" in html

    def test_django_admin_sempre_em_portugues_mesmo_com_accept_language_ingles(
        self, client, usuario_admin
    ):
        headers_en = {"HTTP_ACCEPT_LANGUAGE": "en-US,en;q=0.9"}

        resp_login = client.get("/admin/login/", **headers_en)
        assert resp_login.status_code == 200
        html_login = resp_login.content.decode("utf-8")
        assert 'lang="pt-br"' in html_login
        assert "Usuário:" in html_login
        assert "Acessar" in html_login
        assert "Username:" not in html_login

        usuario_admin.is_superuser = True
        usuario_admin.save()
        client.force_login(usuario_admin)

        for admin_url in [
            "/admin/",
            "/admin/rede/entidade/",
            "/admin/rede/localatuacao/",
            "/admin/rede/agendaacao/",
        ]:
            resp = client.get(admin_url, **headers_en)
            assert resp.status_code == 200
            conteudo = resp.content.decode("utf-8")
            assert 'lang="pt-br"' in conteudo
            assert "Authentication and Authorization" not in conteudo
            assert "Recent actions" not in conteudo
