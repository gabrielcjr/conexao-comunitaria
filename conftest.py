"""Fixtures compartilhadas de testes da Conexão Comunitária."""

from datetime import time
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model

from rede.models import AgendaAcao, Entidade, LocalAtuacao

User = get_user_model()


@pytest.fixture
def usuario_admin(db):
    return User.objects.create_user(
        username="gestor_feira",
        email="gestor@conexaocomunitaria.org.br",
        password="SenhaSeguraAdmin!2026",
        is_staff=True,
    )


@pytest.fixture
def usuario_comum(db):
    return User.objects.create_user(
        username="visitante_comum",
        email="visitante@exemplo.org",
        password="SenhaVisitante!2026",
        is_staff=False,
    )


@pytest.fixture
def client_admin(client, usuario_admin):
    client.force_login(usuario_admin)
    return client


@pytest.fixture
def entidade_sopao(db):
    return Entidade.objects.create(
        nome="Projeto Sopão Solidário FSA",
        sigla="Sopão FSA",
        natureza=Entidade.Natureza.VOLUNTARIA,
        eh_voluntaria=True,
        itens_fornecidos="Sopão e pão",
        bairro_base="Kalilândia",
    )


@pytest.fixture
def entidade_mingau(db):
    return Entidade.objects.create(
        nome="Grupo Mingau da Esperança",
        sigla="Mingau Esperança",
        natureza=Entidade.Natureza.RELIGIOSA,
        eh_voluntaria=True,
        itens_fornecidos="Mingau quente e café",
        bairro_base="Centro",
    )


@pytest.fixture
def entidade_institucional(db):
    return Entidade.objects.create(
        nome="Cozinha Social Feirense",
        sigla="Cozinha Feirense",
        natureza=Entidade.Natureza.INICIATIVA_PRIVADA,
        eh_voluntaria=False,
        itens_fornecidos="Marmitas completas",
        bairro_base="Tomba",
    )


@pytest.fixture
def local_upa(db):
    return LocalAtuacao.objects.create(
        nome="UPA Queimadinha",
        tipo=LocalAtuacao.TipoLocal.UPA,
        bairro="Queimadinha",
        regiao=LocalAtuacao.Regiao.SUL,
        latitude=Decimal("-12.273810"),
        longitude=Decimal("-38.961450"),
        concentracao_estimada=LocalAtuacao.Concentracao.MEDIA,
    )


@pytest.fixture
def local_hospital(db):
    return LocalAtuacao.objects.create(
        nome="Hospital Geral Clériston Andrade",
        tipo=LocalAtuacao.TipoLocal.HOSPITAL,
        bairro="Jardim Cruzeiro",
        regiao=LocalAtuacao.Regiao.NORTE,
        latitude=Decimal("-12.238920"),
        longitude=Decimal("-38.972680"),
        concentracao_estimada=LocalAtuacao.Concentracao.ALTA,
    )


@pytest.fixture
def local_comunidade_desassistida(db):
    return LocalAtuacao.objects.create(
        nome="Comunidade Lagoa Grande",
        tipo=LocalAtuacao.TipoLocal.COMUNIDADE,
        bairro="Rocinha",
        regiao=LocalAtuacao.Regiao.LESTE,
        latitude=Decimal("-12.249100"),
        longitude=Decimal("-38.943800"),
        concentracao_estimada=LocalAtuacao.Concentracao.ALTA,
        necessita_assistencia_urgente=True,
        turnos_desassistidos="Todas as noites sem cobertura",
    )


@pytest.fixture
def agenda_upa_terca_noite(db, entidade_sopao, local_upa):
    return AgendaAcao.objects.create(
        entidade=entidade_sopao,
        local=local_upa,
        frequencia=AgendaAcao.Frequencia.SEMANAL,
        dia_semana=AgendaAcao.DiaSemana.TERCA,
        turno=AgendaAcao.Turno.NOITE,
        horario_inicio=time(19, 30),
        horario_fim=time(20, 30),
        tipo_alimentacao=AgendaAcao.TipoAlimentacao.SOPAO,
        refeicoes_estimadas=60,
    )
