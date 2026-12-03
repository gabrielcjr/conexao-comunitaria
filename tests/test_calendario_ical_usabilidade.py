"""
Testes críticos das melhorias de usabilidade (Fases 1 a 5):
- Resolução ISO week e virada de ano (incluindo semana 53)
- Mesclagem semanal + pontual por semana concreta
- Sobreposição no calendário preservada mesmo sob filtro de entidade
- Modo Horário Real e modal HTMX de ação
- Calendário de planejamento administrativo, controle de acesso e pré-preenchimento
- Feeds iCal (RFC 5545) sem exposição de dados pessoais (LGPD)
- Atalhos temporais do mapa, busca global e PWA offline
"""

from datetime import date, time

import pytest
from django.urls import reverse

from rede.models import AgendaAcao
from rede.services import montar_calendario_semanal, resolver_inicio_semana


@pytest.mark.django_db
class TestMotorCalendarioSemanal:
    def test_resolucao_iso_week_e_virada_de_ano(self):
        assert resolver_inicio_semana("2026-W49") == date(2026, 11, 30)
        assert resolver_inicio_semana("2026-W53") == date(2026, 12, 28)

        hoje = date(2026, 12, 2)  # Quarta-feira
        assert resolver_inicio_semana("semana-invalida", hoje=hoje) == date(
            2026, 11, 30
        )

    def test_mescla_recorrente_semanal_com_pontual_na_semana_correta(
        self,
        entidade_sopao,
        entidade_mingau,
        local_upa,
        local_hospital,
        agenda_upa_terca_noite,
    ):
        # Sábado 05/12/2026 pertence à semana 2026-W49 (30/11 a 06/12)
        AgendaAcao.objects.create(
            entidade=entidade_mingau,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=date(2026, 12, 5),
            turno=AgendaAcao.Turno.MANHA,
            horario_inicio=time(8, 0),
            tipo_alimentacao=AgendaAcao.TipoAlimentacao.MINGAU,
        )

        cal_w49 = montar_calendario_semanal(
            semana_str="2026-W49", hoje=date(2026, 12, 1)
        )
        cal_w50 = montar_calendario_semanal(
            semana_str="2026-W50", hoje=date(2026, 12, 1)
        )
        cal_w48 = montar_calendario_semanal(
            semana_str="2026-W48", hoje=date(2026, 12, 1)
        )

        assert cal_w49["total_acoes_semana"] == 2
        assert cal_w50["total_acoes_semana"] == 1
        assert cal_w48["total_acoes_semana"] == 1

    def test_sobreposicao_no_calendario_mantida_mesmo_com_filtro_por_entidade(
        self,
        entidade_sopao,
        entidade_mingau,
        local_upa,
        agenda_upa_terca_noite,
    ):
        AgendaAcao.objects.create(
            entidade=entidade_mingau,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(20, 0),
        )

        cal_filtrado = montar_calendario_semanal(
            semana_str="2026-W49",
            filtros={"entidade": str(entidade_sopao.id)},
            hoje=date(2026, 12, 1),
        )
        assert cal_filtrado["total_acoes_semana"] == 1
        assert cal_filtrado["total_sobreposicoes_semana"] == 1

        linha_noite = next(
            lin for lin in cal_filtrado["linhas_turnos"] if lin["turno_cod"] == "NOITE"
        )
        cel_terca = linha_noite["celulas"][AgendaAcao.DiaSemana.TERCA]
        assert cel_terca["tem_sobreposicao"] is True
        assert cel_terca["acoes"][0].em_sobreposicao is True

    def test_modo_horario_real_e_modal_detalhe_acao(
        self,
        client,
        entidade_sopao,
        local_upa,
        local_hospital,
        agenda_upa_terca_noite,
    ):
        AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(20, 45),
            tipo_alimentacao=AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
        )

        resp_horarios = client.get(
            reverse("rede:calendario"), {"modo": "horarios", "semana": "2026-W49"}
        )
        assert resp_horarios.status_code == 200
        html_horarios = resp_horarios.content.decode("utf-8")
        assert "19:00" in html_horarios
        assert "20:00" in html_horarios

        resp_modal = client.get(
            reverse("rede:detalhe_acao_modal", args=[agenda_upa_terca_noite.pk])
        )
        assert resp_modal.status_code == 200
        html_modal = resp_modal.content.decode("utf-8")
        assert "https://wa.me/?text=" in html_modal
        assert entidade_sopao.nome in html_modal


@pytest.mark.django_db
class TestPainelPlanejamentoIcalEPwa:
    def test_calendario_planejamento_restrito_e_prefill_de_slot(
        self, client, usuario_admin, usuario_comum, local_upa
    ):
        url_cal = reverse("painel:calendario_planejamento")
        resp_anon = client.get(url_cal)
        assert resp_anon.status_code == 302
        assert "/painel/entrar/" in resp_anon["Location"]

        client.force_login(usuario_comum)
        assert client.get(url_cal).status_code == 403

        client.force_login(usuario_admin)
        resp_admin = client.get(url_cal)
        assert resp_admin.status_code == 200
        assert "Calendário de Planejamento Semanal" in resp_admin.content.decode(
            "utf-8"
        )

        resp_prefill = client.get(
            reverse("painel:agenda_criar"),
            {
                "dia_semana": "2",
                "turno": "NOITE",
                "frequencia": "SEMANAL",
                "local": str(local_upa.id),
            },
        )
        assert resp_prefill.status_code == 200
        form = resp_prefill.context["form"]
        assert form.initial["dia_semana"] == 2
        assert form.initial["turno"] == "NOITE"
        assert form.initial["locais"] == [local_upa.id]

    def test_feeds_ical_rfc5545_semanal_e_pontual(
        self,
        client,
        entidade_sopao,
        local_upa,
        agenda_upa_terca_noite,
    ):
        AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=date(2030, 1, 15),
            turno=AgendaAcao.Turno.MANHA,
            horario_inicio=time(8, 0),
        )

        for url in [
            reverse("rede:ical_geral"),
            reverse("rede:ical_entidade", args=[entidade_sopao.slug]),
            reverse("rede:ical_local", args=[local_upa.slug]),
        ]:
            resp = client.get(url)
            assert resp.status_code == 200
            assert "text/calendar" in resp["Content-Type"]
            body = resp.content.decode("utf-8")
            assert "BEGIN:VCALENDAR" in body
            assert "RRULE:FREQ=WEEKLY;BYDAY=TU" in body
            assert "DTSTART;TZID=America/Sao_Paulo:20300115T080000" in body
            assert "END:VCALENDAR" in body

    def test_atalhos_mapa_busca_global_e_pwa(
        self,
        client,
        entidade_sopao,
        local_upa,
        agenda_upa_terca_noite,
    ):
        resp_agora = client.get(reverse("rede:api_mapa_locais"), {"atalho": "agora"})
        assert resp_agora.status_code == 200

        resp_noite = client.get(
            reverse("rede:api_mapa_locais"), {"atalho": "hoje_noite"}
        )
        assert resp_noite.status_code == 200

        resp_busca = client.get(reverse("rede:busca"), {"q": "UPA"})
        assert resp_busca.status_code == 200
        assert local_upa.nome in resp_busca.content.decode("utf-8")

        resp_manifest = client.get(reverse("rede:pwa_manifest"))
        assert resp_manifest.status_code == 200
        assert "application/manifest+json" in resp_manifest["Content-Type"]

        resp_sw = client.get(reverse("rede:pwa_service_worker"))
        assert resp_sw.status_code == 200
        assert "javascript" in resp_sw["Content-Type"]
        sw_js = resp_sw.content.decode("utf-8")
        assert "/painel/" in sw_js
        assert "conexao-fsa-public-v2" in sw_js
        assert "HX-Request" in sw_js
        assert "/healthz/" in sw_js
        assert "/api/" in sw_js

    def test_vary_hx_request_e_oob_calendario_semanal(
        self, client, agenda_upa_terca_noite
    ):
        for url in [
            reverse("rede:mapa"),
            reverse("rede:agendas"),
            reverse("rede:calendario"),
        ]:
            resp_full = client.get(url)
            assert resp_full.status_code == 200
            assert "HX-Request" in resp_full.get("Vary", "")

        resp_cal_full = client.get(reverse("rede:calendario"))
        assert 'hx-swap-oob="true"' not in resp_cal_full.content.decode("utf-8")

        resp_cal_htmx = client.get(
            reverse("rede:calendario"),
            {"semana": "2026-W50", "modo": "horarios"},
            HTTP_HX_REQUEST="true",
        )
        assert resp_cal_htmx.status_code == 200
        assert "HX-Request" in resp_cal_htmx.get("Vary", "")
        html_htmx = resp_cal_htmx.content.decode("utf-8")
        assert 'id="cal-input-semana"' in html_htmx
        assert 'value="2026-W50"' in html_htmx
        assert 'id="cal-input-modo"' in html_htmx
        assert 'value="horarios"' in html_htmx
        assert 'hx-swap-oob="true"' in html_htmx

    def test_acoes_pontuais_em_sabados_diferentes_nao_colidem_no_modal_nem_matriz(
        self,
        client,
        entidade_sopao,
        entidade_mingau,
        local_hospital,
    ):
        ag1 = AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=date(2030, 1, 5),  # Sábado
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 30),
        )
        AgendaAcao.objects.create(
            entidade=entidade_mingau,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=date(2030, 1, 12),  # Outro sábado
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 30),
        )

        resp_modal = client.get(reverse("rede:detalhe_acao_modal", args=[ag1.pk]))
        assert resp_modal.status_code == 200
        html_modal = resp_modal.content.decode("utf-8")
        assert entidade_mingau.nome not in html_modal

        resp_local = client.get(
            reverse("rede:detalhe_local", args=[local_hospital.slug]),
            {"semana": "2030-W01"},
        )
        assert resp_local.status_code == 200
        matriz = resp_local.context["matriz_turnos"]
        linha_noite = next(lin for lin in matriz if lin["turno_cod"] == "NOITE")
        cel_sabado = linha_noite["dias"][AgendaAcao.DiaSemana.SABADO]
        assert len(cel_sabado["acoes"]) == 1
        assert cel_sabado["sobreposto"] is False

    def test_mapa_atalho_preenche_selects_sem_travar_filtros_futuros(
        self, client, local_upa, agenda_upa_terca_noite
    ):
        resp_atalho = client.get(reverse("rede:mapa"), {"atalho": "hoje_noite"})
        assert resp_atalho.status_code == 200
        html = resp_atalho.content.decode("utf-8")
        assert 'name="atalho"' not in html
        assert 'id="contador-lista-mobile"' in html

        # Mudar explicitamente turno para MANHA mesmo com ?atalho=hoje_noite na query não trava
        resp_api = client.get(
            reverse("rede:api_mapa_locais"),
            {"atalho": "hoje_noite", "turno": "MANHA", "dia_semana": "1"},
        )
        assert resp_api.status_code == 200
        assert resp_api.json()["total"] == 0

        resp_htmx = client.get(
            reverse("rede:mapa"),
            {"status": "ASSISTIDO"},
            HTTP_HX_REQUEST="true",
        )
        assert resp_htmx.status_code == 200
        assert 'hx-swap-oob="true"' in resp_htmx.content.decode("utf-8")

    def test_robots_txt_e_nofollow_bloqueiam_loop_infinito_de_crawlers(
        self, client, agenda_upa_terca_noite
    ):
        resp_robots = client.get(reverse("rede:robots_txt"))
        assert resp_robots.status_code == 200
        assert "text/plain" in resp_robots["Content-Type"]
        robots = resp_robots.content.decode("utf-8")
        assert "Disallow: /agendas/calendario/?" in robots
        assert "Disallow: /painel/" in robots

        resp_sem_qs = client.get(reverse("rede:calendario"))
        assert resp_sem_qs.status_code == 200
        assert "noindex" not in resp_sem_qs.get("X-Robots-Tag", "")
        assert 'rel="nofollow"' in resp_sem_qs.content.decode("utf-8")

        resp_com_qs = client.get(
            reverse("rede:calendario"), {"semana": "2024-W22", "local": "1"}
        )
        assert resp_com_qs.status_code == 200
        assert resp_com_qs.get("X-Robots-Tag") == "noindex, nofollow"
        assert 'rel="nofollow"' in resp_com_qs.content.decode("utf-8")
