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
        assert "/painel/" in resp_sw.content.decode("utf-8")
