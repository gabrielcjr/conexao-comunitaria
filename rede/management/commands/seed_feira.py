"""
Comando `python manage.py seed_feira`:
Popula entidades, locais de atuação de Feira de Santana - BA (UPAs, hospitais,
praças, rodoviária e comunidades desassistidas) e agendas exemplares.
"""

from datetime import time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from rede.models import AgendaAcao, Entidade, LocalAtuacao


class Command(BaseCommand):
    help = "Carrega dados demonstrativos realistas de Feira de Santana - BA (respeitando a LGPD)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--refresh",
            action="store_true",
            help="Limpa os registros atuais de agendas, locais e entidades antes de recriar.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["refresh"]:
            AgendaAcao.objects.all().delete()
            LocalAtuacao.objects.all().delete()
            Entidade.objects.all().delete()
            self.stdout.write(self.style.WARNING("Tabelas limpas (--refresh)."))

        entidades_dados = [
            {
                "nome": "Projeto Sopão & Mingau Fraterno",
                "sigla": "Sopão Fraterno",
                "natureza": Entidade.Natureza.VOLUNTARIA,
                "eh_voluntaria": True,
                "itens_fornecidos": "Sopão de legumes, mingau de milho e pão",
                "bairro_base": "Kalilândia",
                "descricao": (
                    "Grupo voluntário que percorre unidades de saúde à noite levando "
                    "alimento quente a acompanhantes e pessoas em situação de rua."
                ),
                "canal_publico": "@sopaofraternofsa",
            },
            {
                "nome": "Ação Social Pão da Vida",
                "sigla": "Pão da Vida",
                "natureza": Entidade.Natureza.RELIGIOSA,
                "eh_voluntaria": True,
                "itens_fornecidos": "Mingau, café com leite e pão francês",
                "bairro_base": "Centro",
                "descricao": (
                    "Ação pastoral voluntária dedicada ao acolhimento noturno em terminais "
                    "e unidades de pronto atendimento de Feira de Santana."
                ),
                "canal_publico": "@acaopaodavidafsa",
            },
            {
                "nome": "Associação Mãos que Alimentam",
                "sigla": "Mãos que Alimentam",
                "natureza": Entidade.Natureza.ONG,
                "eh_voluntaria": True,
                "itens_fornecidos": "Marmita solidária, sopa e frutas",
                "bairro_base": "Cidade Nova",
                "descricao": (
                    "Associação civil sem fins lucrativos voltada à segurança alimentar "
                    "em praças públicas e unidades de urgência."
                ),
                "email_institucional": "contato@maosquealimentam.org.br",
            },
            {
                "nome": "Cozinha Comunitária Sertão Solidário",
                "sigla": "Sertão Solidário",
                "natureza": Entidade.Natureza.INICIATIVA_PRIVADA,
                "eh_voluntaria": False,
                "itens_fornecidos": "Refeições completas (almoço e jantar)",
                "bairro_base": "Tomba",
                "descricao": (
                    "Iniciativa social mantida por rede de apoiadores locais com equipe "
                    "fixa de preparo e distribuição de marmitas."
                ),
            },
        ]

        entidades_map = {}
        for item in entidades_dados:
            ent, _ = Entidade.objects.update_or_create(
                nome=item["nome"],
                defaults=item,
            )
            entidades_map[ent.sigla] = ent

        locais_dados = [
            {
                "nome": "Hospital Geral Clériston Andrade (HGCA)",
                "tipo": LocalAtuacao.TipoLocal.HOSPITAL,
                "bairro": "Jardim Cruzeiro",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Av. Eduardo Fróes da Mota — Área externa de espera",
                "latitude": Decimal("-12.238920"),
                "longitude": Decimal("-38.972680"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
                "observacoes_publicas": "Grande fluxo de acompanhantes do interior aguardando atendimento.",
            },
            {
                "nome": "UPA Estadual — Mangabeira",
                "tipo": LocalAtuacao.TipoLocal.UPA,
                "bairro": "Mangabeira",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Entorno da recepção externa da UPA Mangabeira",
                "latitude": Decimal("-12.221450"),
                "longitude": Decimal("-38.953120"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "nome": "UPA Municipal da Queimadinha",
                "tipo": LocalAtuacao.TipoLocal.UPA,
                "bairro": "Queimadinha",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Rua Intendente Abdon — Área externa",
                "latitude": Decimal("-12.273810"),
                "longitude": Decimal("-38.961450"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "nome": "Policlínica Municipal do George Américo",
                "tipo": LocalAtuacao.TipoLocal.HOSPITAL,
                "bairro": "George Américo",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Praça externa em frente à Policlínica",
                "latitude": Decimal("-12.215600"),
                "longitude": Decimal("-38.967900"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Falta cobertura noturna de segunda a sexta-feira",
            },
            {
                "nome": "Terminal Rodoviário de Feira de Santana",
                "tipo": LocalAtuacao.TipoLocal.TERMINAL,
                "bairro": "Centro",
                "regiao": LocalAtuacao.Regiao.CENTRO,
                "endereco_referencia": "Av. Presidente Dutra — Plataforma externa",
                "latitude": Decimal("-12.262340"),
                "longitude": Decimal("-38.955180"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "nome": "Praça Padre Ovídio (Praça da Matriz)",
                "tipo": LocalAtuacao.TipoLocal.PRACA,
                "bairro": "Centro",
                "regiao": LocalAtuacao.Regiao.CENTRO,
                "endereco_referencia": "Lateral da Catedral Metropolitana de Sant'Ana",
                "latitude": Decimal("-12.256950"),
                "longitude": Decimal("-38.964210"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "nome": "Entorno da Lagoa Grande / Rocinha",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Rocinha",
                "regiao": LocalAtuacao.Regiao.LESTE,
                "endereco_referencia": "Trecho comunitário próximo à Av. Anel de Contorno",
                "latitude": Decimal("-12.249100"),
                "longitude": Decimal("-38.943800"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Sem nenhuma equipe cadastrada — alta demanda noturna e fins de semana",
                "observacoes_publicas": "Famílias em insegurança alimentar severa mapeadas para acolhimento prioritário.",
            },
            {
                "nome": "Entorno da Estação Nova / Feirinha",
                "tipo": LocalAtuacao.TipoLocal.VIADUTO,
                "bairro": "Estação Nova",
                "regiao": LocalAtuacao.Regiao.OESTE,
                "endereco_referencia": "Largo externo após fechamento comercial",
                "latitude": Decimal("-12.266200"),
                "longitude": Decimal("-38.971900"),
                "concentracao_estimada": LocalAtuacao.Concentracao.CRITICA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Concentração noturna desassistida às segundas, quintas e domingos",
            },
            {
                "nome": "Comunidade Conjunto Aviário — Setor Sul",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Aviário",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Praça comunitária do setor sul",
                "latitude": Decimal("-12.301200"),
                "longitude": Decimal("-38.948300"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Necessita ações de sopão, mingau ou cestas aos sábados e domingos",
            },
        ]

        locais_map = {}
        for item in locais_dados:
            loc, _ = LocalAtuacao.objects.update_or_create(
                nome=item["nome"],
                defaults=item,
            )
            locais_map[loc.nome] = loc

        hoje = timezone.localdate()
        proximo_sabado = hoje + timedelta(days=(5 - hoje.weekday()) % 7 or 7)

        agendas_dados = [
            # Mesma entidade atendendo DOIS locais no mesmo turno (Terça à Noite — Sopão e Mingau!)
            {
                "entidade": entidades_map["Sopão Fraterno"],
                "local": locais_map["Hospital Geral Clériston Andrade (HGCA)"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.TERCA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": time(19, 30),
                "horario_fim": time(20, 30),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
                "itens_detalhe": "1ª parada da rota: sopão de legumes e mingau quente",
                "refeicoes_estimadas": 90,
            },
            {
                "entidade": entidades_map["Sopão Fraterno"],
                "local": locais_map["UPA Estadual — Mangabeira"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.TERCA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": time(20, 45),
                "horario_fim": time(21, 45),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
                "itens_detalhe": "2ª parada da mesma rota noturna",
                "refeicoes_estimadas": 65,
            },
            # Rodoviária atendida sexta à noite
            {
                "entidade": entidades_map["Pão da Vida"],
                "local": locais_map["Terminal Rodoviário de Feira de Santana"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.SEXTA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": time(20, 0),
                "horario_fim": time(21, 30),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.CAFE_LANCHE,
                "itens_detalhe": "Café com leite, mingau e pães",
                "refeicoes_estimadas": 80,
            },
            # Sobreposição ilustrativa na UPA Queimadinha (Quarta à Noite: duas entidades!)
            {
                "entidade": entidades_map["Pão da Vida"],
                "local": locais_map["UPA Municipal da Queimadinha"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.QUARTA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": time(19, 30),
                "horario_fim": time(20, 30),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.MINGAU,
                "itens_detalhe": "Mingau de aveia e milho",
                "refeicoes_estimadas": 50,
            },
            {
                "entidade": entidades_map["Mãos que Alimentam"],
                "local": locais_map["UPA Municipal da Queimadinha"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.QUARTA,
                "turno": AgendaAcao.Turno.NOITE,
                "horario_inicio": time(20, 0),
                "horario_fim": time(21, 0),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.SOPAO,
                "itens_detalhe": "Sopão solidário (exemplo de turno sobreposto para diálogo)",
                "refeicoes_estimadas": 55,
            },
            # Praça da Matriz domingo pela manhã
            {
                "entidade": entidades_map["Mãos que Alimentam"],
                "local": locais_map["Praça Padre Ovídio (Praça da Matriz)"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.DOMINGO,
                "turno": AgendaAcao.Turno.MANHA,
                "horario_inicio": time(7, 30),
                "horario_fim": time(9, 0),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.CAFE_LANCHE,
                "itens_detalhe": "Café da manhã solidário dominical",
                "refeicoes_estimadas": 100,
            },
            # Policlínica George Américo (cobertura parcial apenas quarta à tarde)
            {
                "entidade": entidades_map["Sertão Solidário"],
                "local": locais_map["Policlínica Municipal do George Américo"],
                "frequencia": AgendaAcao.Frequencia.SEMANAL,
                "dia_semana": AgendaAcao.DiaSemana.QUARTA,
                "turno": AgendaAcao.Turno.TARDE,
                "horario_inicio": time(12, 30),
                "horario_fim": time(13, 30),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.MARMITA,
                "itens_detalhe": "Marmitas completas no horário de almoço",
                "refeicoes_estimadas": 75,
            },
            # Ação pontual futura no sábado
            {
                "entidade": entidades_map["Sertão Solidário"],
                "local": locais_map["Hospital Geral Clériston Andrade (HGCA)"],
                "frequencia": AgendaAcao.Frequencia.PONTUAL,
                "data_especifica": proximo_sabado,
                "turno": AgendaAcao.Turno.MANHA,
                "horario_inicio": time(8, 0),
                "horario_fim": time(9, 30),
                "tipo_alimentacao": AgendaAcao.TipoAlimentacao.CAFE_LANCHE,
                "itens_detalhe": "Mutirão especial de café da manhã de sábado",
                "refeicoes_estimadas": 110,
            },
        ]

        for ag in agendas_dados:
            AgendaAcao.objects.get_or_create(
                entidade=ag["entidade"],
                local=ag["local"],
                frequencia=ag["frequencia"],
                dia_semana=ag.get("dia_semana"),
                data_especifica=ag.get("data_especifica"),
                turno=ag["turno"],
                defaults={
                    "horario_inicio": ag["horario_inicio"],
                    "horario_fim": ag["horario_fim"],
                    "tipo_alimentacao": ag["tipo_alimentacao"],
                    "itens_detalhe": ag["itens_detalhe"],
                    "refeicoes_estimadas": ag["refeicoes_estimadas"],
                    "ativa": True,
                },
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed Feira de Santana concluído: {Entidade.objects.count()} entidades, "
                f"{LocalAtuacao.objects.count()} locais e {AgendaAcao.objects.count()} agendas."
            )
        )
