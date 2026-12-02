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

        html_home = client.get(reverse("rede:home")).content.decode("utf-8")
        assert "Tive fome e me deste de comer" in html_home
        assert "Mateus 25:35" in html_home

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

    def test_observacoes_internas_visiveis_no_painel_e_ocultas_ao_publico(
        self, client, client_admin
    ):
        nota_secreta = "NOTA_INTERNA_CONFIDENCIAL_CONFERIR_MANUSCRITO_987"
        ent = Entidade.objects.create(
            nome="Instituto Teste Transparência",
            sigla="ITT",
            natureza=Entidade.Natureza.INSTITUTO,
            itens_fornecidos="Marmitas e frutas",
            endereco_sede="Rua das Palmeiras, nº 50 — Mangabeira",
            atende_na_sede=True,
            locais_distribuicao_resumo="Na própria sede",
            frequencia_atuacao="Segunda a sexta",
            quantidade_ofertada="120 refeições",
            pendente_confirmacao=True,
            observacoes_internas=nota_secreta,
            ativa=True,
        )

        # Páginas públicas exibem campos institucionais, mas NUNCA observacoes_internas
        for url_pub in [
            reverse("rede:entidades"),
            reverse("rede:entidades") + "?na_sede=1",
            reverse("rede:detalhe_entidade", args=[ent.slug]),
        ]:
            resp_pub = client.get(url_pub)
            assert resp_pub.status_code == 200
            html_pub = resp_pub.content.decode("utf-8")
            assert "120 refeições" in html_pub
            assert nota_secreta not in html_pub

        # Painel administrativo exibe observacoes_internas e filtra pendentes=1
        resp_painel = client_admin.get(
            reverse("painel:entidades_lista") + "?pendentes=1"
        )
        assert resp_painel.status_code == 200
        html_painel = resp_painel.content.decode("utf-8")
        assert nota_secreta in html_painel
        assert "Confirmar dados" in html_painel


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
        # Simula fixture demonstrativa antiga que deve ser removida no --refresh
        Entidade.objects.create(
            nome="Projeto Sopão & Mingau Fraterno",
            itens_fornecidos="Sopão demonstrativo antigo",
        )

        call_command("seed_feira", "--refresh")
        assert not Entidade.objects.filter(
            nome="Projeto Sopão & Mingau Fraterno"
        ).exists()

        qtd_entidades = Entidade.objects.count()
        qtd_ativas = Entidade.objects.filter(ativa=True).count()
        qtd_locais = LocalAtuacao.objects.count()
        qtd_agendas = AgendaAcao.objects.count()

        assert qtd_entidades == 25
        assert qtd_ativas == 24
        assert qtd_locais >= 25
        assert qtd_agendas >= 40

        vila_feliz = Entidade.objects.get(
            nome="Associação Comunitária Rural de Vila Feliz"
        )
        assert vila_feliz.quantidade_ofertada == "116 refeições"
        assert vila_feliz.atende_na_sede is True

        feira_ix = Entidade.objects.get(
            nome="Associação Residencial de Moradores do Conjunto Feira IX"
        )
        assert feira_ix.quantidade_ofertada == "200 refeições"

        # Garante que nenhuma entidade ativa exponha nome pessoal da planilha (LGPD)
        for ent_pub in Entidade.objects.filter(ativa=True):
            assert "Elanny" not in ent_pub.nome
            assert "NÃO COMPREENDI" not in ent_pub.nome

        # Segunda execução sem --refresh permanece idempotente
        call_command("seed_feira")
        assert Entidade.objects.count() == qtd_entidades
        assert LocalAtuacao.objects.count() == qtd_locais
        assert AgendaAcao.objects.count() == qtd_agendas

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

    def test_painel_edicao_oculta_inativos_exibe_erro_lgpd_e_preserva_paginacao(
        self,
        client_admin,
        entidade_sopao,
        local_upa,
        agenda_upa_terca_noite,
    ):
        from datetime import time

        ent_inativa = Entidade.objects.create(
            nome="Entidade Inativa Teste",
            itens_fornecidos="Sopão",
            ativa=False,
            pendente_confirmacao=True,
        )
        loc_inativo = LocalAtuacao.objects.create(
            nome="Local Inativo Teste",
            tipo=LocalAtuacao.TipoLocal.PRACA,
            bairro="Centro",
            latitude="-12.259720",
            longitude="-38.964720",
            ativo=False,
        )

        # Formulário de edição não lista entidades/locais inativos nos selects
        resp_get = client_admin.get(
            reverse("painel:agenda_editar", args=[agenda_upa_terca_noite.pk])
        )
        assert resp_get.status_code == 200
        form = resp_get.context["form"]
        assert ent_inativa not in form.fields["entidade"].queryset
        assert loc_inativo not in form.fields["local"].queryset

        # Erro LGPD em itens_detalhe é exibido explicitamente no template de edição
        resp_post = client_admin.post(
            reverse("painel:agenda_editar", args=[agenda_upa_terca_noite.pk]),
            data={
                "entidade": entidade_sopao.id,
                "local": local_upa.id,
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.TERCA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": "19:30",
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
                "itens_detalhe": "Contato CPF 123.456.789-00",
                "refeicoes_estimadas": 60,
                "ativa": "on",
            },
        )
        assert resp_post.status_code == 200
        assert "conformidade com a LGPD" in resp_post.content.decode("utf-8")

        # locais_lista não renderiza link público Ver Matriz para local inativo
        resp_locais = client_admin.get(reverse("painel:locais_lista"))
        assert resp_locais.status_code == 200
        html_locais = resp_locais.content.decode("utf-8")
        assert reverse("rede:detalhe_local", args=[local_upa.slug]) in html_locais
        assert reverse("rede:detalhe_local", args=[loc_inativo.slug]) not in html_locais

        # Paginação em agendas_lista preserva filtro ?entidade=<id>
        for idx in range(27):
            AgendaAcao.objects.create(
                entidade=entidade_sopao,
                local=local_upa,
                frequencia=AgendaAcao.Frequencia.SEMANAL,
                dia_semana=idx % 7,
                turno=AgendaAcao.Turno.MANHA,
                horario_inicio=time(7, idx % 60),
                ativa=True,
            )
        resp_pag = client_admin.get(
            reverse("painel:agendas_lista"), {"entidade": str(entidade_sopao.id)}
        )
        assert resp_pag.status_code == 200
        assert f"page=2&entidade={entidade_sopao.id}" in resp_pag.content.decode(
            "utf-8"
        )
