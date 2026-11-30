"""
Testes críticos das regras centrais de negócio:
1. Mesma entidade atendendo múltiplos locais num mesmo turno (ex.: sopão e mingau).
2. Detecção híbrida de sobreposição (Semanal × Semanal, Pontual × Semanal,
   Semanal × Pontual futura, Pontual × Pontual) gerando ALERTA sem bloquear o voluntariado.
3. Classificação territorial de locais assistidos, sobrepostos, parciais e desassistidos.
"""

from datetime import date, time, timedelta

import pytest
from django.contrib.messages import get_messages
from django.urls import reverse

from rede.models import AgendaAcao
from rede.services import (
    StatusCobertura,
    construir_panorama_territorial,
    mapear_sobreposicoes_vigentes,
    verificar_sobreposicao_candidata,
)


@pytest.mark.django_db
class TestMesmaEntidadeMultiplosLocaisNoMesmoTurno:
    def test_mesma_entidade_pode_atuar_em_dois_locais_no_mesmo_turno_sem_alerta(
        self,
        entidade_sopao,
        local_upa,
        local_hospital,
        agenda_upa_terca_noite,
    ):
        # A mesma entidade do sopão/mingau agenda também o Hospital na mesma Terça à Noite
        verificacao = verificar_sobreposicao_candidata(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.NOITE,
        )
        assert verificacao.possui_alerta_outra_entidade is False
        assert verificacao.possui_qualquer_alerta is False

        segunda_parada = AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(20, 45),
            tipo_alimentacao=AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
            refeicoes_estimadas=80,
        )
        assert segunda_parada.pk is not None

        alertas, sobrepostas_ids, _ = mapear_sobreposicoes_vigentes()
        assert alertas == []
        assert sobrepostas_ids == set()

    def test_formulario_painel_cria_rota_multilocal_num_unico_envio(
        self,
        client_admin,
        entidade_sopao,
        local_upa,
        local_hospital,
    ):
        resposta = client_admin.post(
            reverse("painel:agenda_criar"),
            data={
                "entidade": entidade_sopao.id,
                "locais": [local_upa.id, local_hospital.id],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.QUINTA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": "19:30",
                "horario_fim": "21:30",
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
                "itens_detalhe": "Rota completa sopão e mingau",
                "refeicoes_estimadas": 70,
                "ativa": "on",
            },
        )
        assert resposta.status_code == 302
        agendas = AgendaAcao.objects.filter(
            entidade=entidade_sopao,
            dia_semana=AgendaAcao.DiaSemana.QUINTA,
            turno=AgendaAcao.Turno.NOITE,
        )
        assert agendas.count() == 2
        assert {ag.local_id for ag in agendas} == {local_upa.id, local_hospital.id}


@pytest.mark.django_db
class TestDeteccaoHibridaDeSobreposicaoSemBloqueio:
    def test_semanal_vs_semanal_gera_alerta_e_sugere_local_desassistido_sem_bloquear(
        self,
        client_admin,
        entidade_sopao,
        entidade_mingau,
        local_upa,
        local_comunidade_desassistida,
        agenda_upa_terca_noite,
    ):
        verif = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.NOITE,
        )
        assert verif.possui_alerta_outra_entidade is True
        assert verif.conflitos_outras_entidades[0].entidade == entidade_sopao
        assert local_comunidade_desassistida in verif.locais_alternativos_sugeridos

        # Ao salvar via painel, NÃO bloqueia o voluntariado, mas emite alerta warning!
        resposta = client_admin.post(
            reverse("painel:agenda_criar"),
            data={
                "entidade": entidade_mingau.id,
                "locais": [local_upa.id],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.TERCA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": "20:00",
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.MINGAU,
                "refeicoes_estimadas": 50,
                "ativa": "on",
            },
            follow=True,
        )
        assert resposta.status_code == 200
        assert AgendaAcao.objects.filter(local=local_upa, ativa=True).count() == 2

        mensagens = [m for m in get_messages(resposta.wsgi_request)]
        tags = " ".join(m.tags for m in mensagens)
        textos = " ".join(str(m) for m in mensagens)
        assert "warning" in tags
        assert entidade_sopao.nome in textos

    def test_pontual_futura_vs_semanal_detecta_sobreposicao(
        self,
        entidade_sopao,
        entidade_mingau,
        local_upa,
        agenda_upa_terca_noite,
    ):
        hoje_ref = date(2026, 12, 1)  # Terça-feira
        proxima_terca = date(2026, 12, 8)  # Também Terça-feira (weekday == 1)

        verif = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=proxima_terca,
            turno=AgendaAcao.Turno.NOITE,
            hoje=hoje_ref,
        )
        assert verif.possui_alerta_outra_entidade is True
        assert verif.conflitos_outras_entidades[0].entidade == entidade_sopao

    def test_semanal_vs_pontual_futura_detecta_mas_ignora_pontual_passada(
        self,
        entidade_sopao,
        entidade_mingau,
        local_hospital,
    ):
        hoje_ref = date(2026, 12, 10)
        quarta_passada = date(2026, 12, 2)  # Passado (Quarta-feira, weekday == 2)
        quarta_futura = date(2026, 12, 16)  # Futuro (Quarta-feira, weekday == 2)

        AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=quarta_passada,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 0),
        )

        # Apenas ação passada: NÃO deve gerar falso alerta
        verif_sem_futura = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.QUARTA,
            turno=AgendaAcao.Turno.NOITE,
            hoje=hoje_ref,
        )
        assert verif_sem_futura.possui_alerta_outra_entidade is False

        # Adicionando ação pontual futura no mesmo dia da semana: DEVE alertar
        AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=quarta_futura,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 0),
        )
        verif_com_futura = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.QUARTA,
            turno=AgendaAcao.Turno.NOITE,
            hoje=hoje_ref,
        )
        assert verif_com_futura.possui_alerta_outra_entidade is True

    def test_duas_acoes_pontuais_em_tercas_diferentes_nao_colidem(
        self,
        entidade_sopao,
        entidade_mingau,
        local_hospital,
    ):
        terca_1 = date(2026, 12, 8)
        terca_2 = terca_1 + timedelta(days=7)

        AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=terca_1,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 30),
        )

        # Outra terça-feira distinta -> sem conflito!
        verif_outra_data = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=terca_2,
            turno=AgendaAcao.Turno.NOITE,
            hoje=date(2026, 12, 1),
        )
        assert verif_outra_data.possui_alerta_outra_entidade is False

        # Mesma data exata -> conflito!
        verif_mesma_data = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=terca_1,
            turno=AgendaAcao.Turno.NOITE,
            hoje=date(2026, 12, 1),
        )
        assert verif_mesma_data.possui_alerta_outra_entidade is True

    def test_turnos_diferentes_no_mesmo_local_e_dia_nao_geram_sobreposicao(
        self,
        entidade_mingau,
        local_upa,
        agenda_upa_terca_noite,
    ):
        verif = verificar_sobreposicao_candidata(
            entidade=entidade_mingau,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.MANHA,
        )
        assert verif.possui_alerta_outra_entidade is False


@pytest.mark.django_db
class TestClassificacaoCoberturaTerritorial:
    def test_classifica_assistido_desassistido_parcial_e_sobreposto(
        self,
        entidade_sopao,
        entidade_mingau,
        local_upa,
        local_hospital,
        local_comunidade_desassistida,
        agenda_upa_terca_noite,
    ):
        # Hospital com ação, porém marcado com necessidade urgente em outros turnos -> PARCIAL_PRIORITARIO
        local_hospital.necessita_assistencia_urgente = True
        local_hospital.save()
        AgendaAcao.objects.create(
            entidade=entidade_sopao,
            local=local_hospital,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.SEXTA,
            turno=AgendaAcao.Turno.TARDE,
            horario_inicio=time(13, 0),
        )

        # UPA ganha segunda entidade na mesma Terça à Noite -> SOBREPOSTO
        AgendaAcao.objects.create(
            entidade=entidade_mingau,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.TERCA,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(20, 0),
        )

        panorama = construir_panorama_territorial()
        por_id = {loc.id: loc.status_meta["codigo"] for loc in panorama["locais"]}

        assert por_id[local_upa.id] == StatusCobertura.SOBREPOSTO
        assert por_id[local_hospital.id] == StatusCobertura.PARCIAL_PRIORITARIO
        assert por_id[local_comunidade_desassistida.id] == StatusCobertura.DESASSISTIDO
