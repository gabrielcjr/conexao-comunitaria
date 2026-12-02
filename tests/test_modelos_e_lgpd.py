"""Testes críticos de modelos, validação de horários e proteção de dados (LGPD)."""

from datetime import date, time
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from rede.models import AgendaAcao, Entidade, LocalAtuacao


@pytest.mark.django_db
class TestModelosELgpd:
    def test_bloqueia_cpf_em_campos_publicos_por_lgpd(self):
        entidade = Entidade(
            nome="Grupo Bom Samaritano",
            itens_fornecidos="Sopa",
            descricao="Responsável João CPF 123.456.789-00 na coordenação.",
        )
        with pytest.raises(ValidationError) as exc:
            entidade.full_clean()
        assert "LGPD" in str(exc.value)

    def test_bloqueia_cpf_em_endereco_sede_e_locais_distribuicao(self):
        ent_sede = Entidade(
            nome="Associação Teste Sede",
            itens_fornecidos="Quentinhas",
            endereco_sede="Rua A, nº 10 — Resp. 111.222.333-44",
        )
        with pytest.raises(ValidationError) as exc_sede:
            ent_sede.full_clean()
        assert "LGPD" in str(exc_sede.value)

        ent_dist = Entidade(
            nome="Associação Teste Distribuição",
            itens_fornecidos="Sopão",
            locais_distribuicao_resumo="Entrega para cadastro 99988877766",
        )
        with pytest.raises(ValidationError) as exc_dist:
            ent_dist.full_clean()
        assert "LGPD" in str(exc_dist.value)

    def test_novos_campos_cadastrais_piloto_entidade(self):
        ent = Entidade.objects.create(
            nome="Associação Comunitária Vila Solidária",
            sigla="ACVS",
            natureza=Entidade.Natureza.ASSOCIACAO,
            eh_voluntaria=True,
            endereco_sede="Rua Eva, nº 30 — Pedra Ferrada",
            bairro_base="Pedra Ferrada",
            atende_na_sede=True,
            itens_fornecidos="Refeições completas",
            locais_distribuicao_resumo="Na própria sede e comunidades vizinhas",
            frequencia_atuacao="Quartas, quintas e sextas-feiras",
            quantidade_ofertada="116 refeições",
            pendente_confirmacao=True,
            observacoes_internas="Confirmar complemento do número na próxima visita.",
        )
        ent.full_clean()
        assert ent.atende_na_sede is True
        assert ent.quantidade_ofertada == "116 refeições"
        assert ent.pendente_confirmacao is True
        assert str(ent) == "Associação Comunitária Vila Solidária (ACVS)"

    def test_suporta_entidades_voluntarias_e_nao_voluntarias(
        self, entidade_sopao, entidade_institucional
    ):
        assert entidade_sopao.eh_voluntaria is True
        assert entidade_institucional.eh_voluntaria is False
        assert entidade_sopao.slug == "projeto-sopao-solidario-fsa"

    def test_identifica_unidades_de_saude_upa_e_hospital(
        self, local_upa, local_hospital, local_comunidade_desassistida
    ):
        assert local_upa.eh_unidade_saude is True
        assert local_hospital.eh_unidade_saude is True
        assert local_comunidade_desassistida.eh_unidade_saude is False

    def test_agenda_semanal_exige_dia_da_semana_e_limpa_data_especifica(
        self, entidade_sopao, local_upa
    ):
        agenda_invalida = AgendaAcao(
            entidade=entidade_sopao,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=None,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 0),
        )
        with pytest.raises(ValidationError):
            agenda_invalida.full_clean()

        agenda_valida = AgendaAcao(
            entidade=entidade_sopao,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.SEMANAL,
            dia_semana=AgendaAcao.DiaSemana.QUINTA,
            data_especifica=date(2026, 12, 10),
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(19, 0),
        )
        agenda_valida.full_clean()
        agenda_valida.save()
        assert agenda_valida.data_especifica is None

    def test_agenda_pontual_calcula_dia_da_semana_automaticamente(
        self, entidade_sopao, local_upa
    ):
        # 2026-12-08 é uma Terça-feira (weekday == 1)
        data_terca = date(2026, 12, 8)
        agenda = AgendaAcao(
            entidade=entidade_sopao,
            local=local_upa,
            frequencia=AgendaAcao.Frequencia.PONTUAL,
            data_especifica=data_terca,
            turno=AgendaAcao.Turno.NOITE,
            horario_inicio=time(20, 0),
        )
        agenda.full_clean()
        agenda.save()
        assert agenda.dia_semana == AgendaAcao.DiaSemana.TERCA

    def test_valida_coordenadas_geograficas_invalidas(self):
        local = LocalAtuacao(
            nome="Local Coordenada Inválida",
            tipo=LocalAtuacao.TipoLocal.PRACA,
            bairro="Centro",
            latitude=Decimal("-95.000000"),
            longitude=Decimal("-38.960000"),
        )
        with pytest.raises(ValidationError):
            local.full_clean()

    def test_bloqueia_cpf_em_campos_secundarios_de_entidade_e_local(self):
        ent = Entidade(
            nome="Associação Teste Secundário",
            itens_fornecidos="Sopão",
            quantidade_ofertada="50 porções (resp. 123.456.789-00)",
        )
        with pytest.raises(ValidationError) as exc_ent:
            ent.full_clean()
        assert "LGPD" in str(exc_ent.value)

        loc = LocalAtuacao(
            nome="Ponto Teste Referência",
            tipo=LocalAtuacao.TipoLocal.PRACA,
            bairro="Centro",
            endereco_referencia="Em frente ao 000.111.222-33",
            latitude=Decimal("-12.259720"),
            longitude=Decimal("-38.964720"),
        )
        with pytest.raises(ValidationError) as exc_loc:
            loc.full_clean()
        assert "LGPD" in str(exc_loc.value)
