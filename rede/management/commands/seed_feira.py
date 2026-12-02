"""
Comando `python manage.py seed_feira`:
Carrega o cadastro oficial normalizado das 25 instituições mapeadas no Projeto Piloto
da Conexão Comunitária em Feira de Santana - BA, com pontos geolocalizados e agendas
semanais reais (em estrita conformidade com a LGPD).
"""

from datetime import time
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from rede.models import AgendaAcao, Entidade, LocalAtuacao


class Command(BaseCommand):
    help = (
        "Carrega as 25 instituições oficiais do levantamento piloto da Conexão "
        "Comunitária em Feira de Santana - BA (respeitando a LGPD)."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--refresh",
            action="store_true",
            help="Remove integralmente agendas, locais e entidades anteriores antes de importar.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if options["refresh"]:
            AgendaAcao.objects.all().delete()
            LocalAtuacao.objects.all().delete()
            Entidade.objects.all().delete()
            self.stdout.write(
                self.style.WARNING(
                    "Registros anteriores removidos com sucesso (--refresh)."
                )
            )

        entidades_dados = [
            # Nº 1 — Formulário manuscrito parcialmente ilegível (mantido inativo até confirmação)
            {
                "chave": "item_1_sao_jose",
                "nome": "Entidade em Confirmação Cadastral — São José (Item Nº 1)",
                "sigla": "",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Distrito de Maria Quitéria / Povoado de São José (em confirmação)",
                "bairro_base": "Maria Quitéria / São José",
                "atende_na_sede": False,
                "itens_fornecidos": "Em confirmação cadastral",
                "locais_distribuicao_resumo": "São José / Distrito de Maria Quitéria (em confirmação)",
                "frequencia_atuacao": "Em confirmação",
                "quantidade_ofertada": "",
                "descricao": "",
                "pendente_confirmacao": True,
                "observacoes_internas": (
                    "Item Nº 1 da planilha piloto (Página 1): formulário manuscrito com "
                    "leitura parcial ('São José / Morro...'). Confirmar nome oficial, "
                    "alimentos ofertados, locais e dias da semana com a instituição antes "
                    "de ativar na listagem pública."
                ),
                "ativa": False,
            },
            # Nº 2
            {
                "chave": "projeto_para_todos",
                "nome": "Associação Um Projeto Para Todos",
                "sigla": "Um Projeto Para Todos",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Parque Lagoa Subaé",
                "bairro_base": "Parque Lagoa Subaé",
                "atende_na_sede": False,
                "itens_fornecidos": "Quentinhas",
                "locais_distribuicao_resumo": "Parque Lagoa Subaé",
                "frequencia_atuacao": "Terças, quintas e sextas-feiras",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação comunitária atuante na oferta regular de quentinhas "
                    "para famílias em situação de vulnerabilidade no Parque Lagoa Subaé."
                ),
                "ativa": True,
            },
            # Nº 3
            {
                "chave": "conect_vida",
                "nome": "Conect Vida",
                "sigla": "Conect Vida",
                "natureza": Entidade.Natureza.ONG,
                "eh_voluntaria": True,
                "endereco_sede": "Bairro Conceição",
                "bairro_base": "Conceição",
                "atende_na_sede": False,
                "itens_fornecidos": "Quentinhas (almoço e jantar)",
                "locais_distribuicao_resumo": (
                    "Conceição, Santo Antônio dos Prazeres (Aeroporto) e Alto do Rosário"
                ),
                "frequencia_atuacao": (
                    "Segunda, terça e quinta-feira (almoço) · Quinta-feira (jantar)"
                ),
                "quantidade_ofertada": "",
                "descricao": (
                    "Iniciativa social dedicada ao preparo e distribuição de refeições "
                    "prontas (almoço e jantar) na região da Conceição, Aeroporto e Alto do Rosário."
                ),
                "ativa": True,
            },
            # Nº 4
            {
                "chave": "odunge",
                "nome": "Núcleo Cultural, Educacional e Social Quilombola Odungê",
                "sigla": "Núcleo Odungê",
                "natureza": Entidade.Natureza.ONG,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Senai, nº 127-B — Campo Limpo",
                "bairro_base": "Campo Limpo",
                "atende_na_sede": True,
                "itens_fornecidos": "Leite (PAA), sopa, mingau, feijão e cestas básicas",
                "locais_distribuicao_resumo": (
                    "Território 2, Distrito de Tiquaruçu, São José (Maria Quitéria), "
                    "Novo Horizonte e Pé de Serra"
                ),
                "frequencia_atuacao": "Conforme entregas do PAA e disponibilidade de doações",
                "quantidade_ofertada": "",
                "descricao": (
                    "Organização quilombola com atuação cultural, educacional e de segurança "
                    "alimentar em bairros periféricos e comunidades rurais de Feira de Santana."
                ),
                "ativa": True,
            },
            # Nº 5
            {
                "chave": "feira_ix",
                "nome": "Associação Residencial de Moradores do Conjunto Feira IX",
                "sigla": "Moradores Feira IX",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua E, nº 32-A — Conjunto Feira IX (Calumbi)",
                "bairro_base": "Calumbi / Conjunto Feira IX",
                "atende_na_sede": True,
                "itens_fornecidos": "Almoço, jantar e lanches",
                "locais_distribuicao_resumo": "Na própria sede da Associação (Conjunto Feira IX)",
                "frequencia_atuacao": "Terças, quartas e quintas-feiras",
                "quantidade_ofertada": "200 refeições",
                "descricao": (
                    "Associação de moradores que prepara e serve 200 refeições e lanches "
                    "na sede comunitária do Conjunto Feira IX."
                ),
                "ativa": True,
            },
            # Nº 6
            {
                "chave": "voluntarios_doacao",
                "nome": "Grupo de Voluntários Doação",
                "sigla": "Voluntários Doação",
                "natureza": Entidade.Natureza.VOLUNTARIA,
                "eh_voluntaria": True,
                "endereco_sede": "Rua E1 — Conjunto Feira X",
                "bairro_base": "Conjunto Feira X",
                "atende_na_sede": False,
                "itens_fornecidos": "Mingau, sopa, pão, cuscuz, café, chá e suco",
                "locais_distribuicao_resumo": (
                    "UPA Estadual Clériston Andrade, IEC, Hospital Geral Clériston "
                    "Andrade (HGCA) e vias públicas"
                ),
                "frequencia_atuacao": "Quartas-feiras à noite",
                "quantidade_ofertada": "",
                "descricao": (
                    "Grupo voluntário que percorre unidades hospitalares, UPAs e vias "
                    "públicas nas noites de quarta-feira levando alimentação quente."
                ),
                "ativa": True,
            },
            # Nº 7
            {
                "chave": "vamos_cuidar",
                "nome": "Grupo Vamos Cuidar de Você",
                "sigla": "Vamos Cuidar de Você",
                "natureza": Entidade.Natureza.VOLUNTARIA,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Papa João XXIII, nº 1008 — Jardim Acácia",
                "bairro_base": "Jardim Acácia",
                "atende_na_sede": True,
                "itens_fornecidos": "Almoço, frutas e lanches",
                "locais_distribuicao_resumo": "Na própria sede do grupo",
                "frequencia_atuacao": "Segunda a sexta-feira",
                "quantidade_ofertada": "",
                "descricao": (
                    "Grupo solidário que acolhe e oferta almoço, frutas e lanches "
                    "de segunda a sexta-feira em sua sede."
                ),
                "pendente_confirmacao": True,
                "observacoes_internas": (
                    "Item Nº 7 da planilha piloto: confirmar número exato do imóvel na "
                    "Rua Papa João XXIII (1008) e eventual complemento."
                ),
                "ativa": True,
            },
            # Nº 8
            {
                "chave": "coobfes",
                "nome": "COOBFES — Cooperativa de Beneficiamento da Agricultura Familiar",
                "sigla": "COOBFES",
                "natureza": Entidade.Natureza.COOPERATIVA,
                "eh_voluntaria": False,
                "endereco_sede": "Povoado de Lagoa Grande — Distrito de Maria Quitéria",
                "bairro_base": "Maria Quitéria (Lagoa Grande)",
                "atende_na_sede": False,
                "itens_fornecidos": "Sequilhos, broa, beiju e derivados da agricultura familiar",
                "locais_distribuicao_resumo": (
                    "Lagoa Grande e comunidades do Distrito de Maria Quitéria"
                ),
                "frequencia_atuacao": "Produção contínua / conforme entregas comunitárias",
                "quantidade_ofertada": "",
                "descricao": (
                    "Cooperativa de beneficiamento no Distrito de Maria Quitéria dedicada "
                    "à produção de panificados e derivados da mandioca da agricultura familiar."
                ),
                "pendente_confirmacao": True,
                "observacoes_internas": (
                    "Item Nº 8 da planilha piloto: na transcrição manuscrita original os itens "
                    "alimentares ('sequilho, broa, beiju...') estavam deslocados de coluna; "
                    "confirmar dias e pontos exatos de distribuição com a cooperativa."
                ),
                "ativa": True,
            },
            # Nº 9 — Nome pessoal omitido por proteção LGPD; mantido nome institucional da associação
            {
                "chave": "conviva_aviario",
                "nome": "Associação dos Mutuários do Condomínio Vida Nova Aviário (Conviva)",
                "sigla": "Conviva Aviário",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Condomínio Vida Nova Aviário — Bairro Aviário",
                "bairro_base": "Aviário",
                "atende_na_sede": True,
                "itens_fornecidos": "Refeições prontas e kits de alimentos",
                "locais_distribuicao_resumo": "Condomínio Vida Nova Aviário e entorno no Bairro Aviário",
                "frequencia_atuacao": "Segundas, quartas e quintas-feiras (conforme arrecadações)",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação comunitária de moradores do Condomínio Vida Nova Aviário "
                    "voltada à segurança alimentar de famílias residentes e entorno."
                ),
                "pendente_confirmacao": True,
                "observacoes_internas": (
                    "Item Nº 9 da planilha piloto: nome pessoal da representante omitido "
                    "dos campos públicos em conformidade com a LGPD. Instituição relatou "
                    "dificuldade de insumos para manter regularidade contínua."
                ),
                "ativa": True,
            },
            # Nº 10
            {
                "chave": "asfs",
                "nome": "Associação dos Surdos de Feira de Santana",
                "sigla": "ASFS",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua da Concórdia, nº 265-C — Queimadinha",
                "bairro_base": "Queimadinha",
                "atende_na_sede": True,
                "itens_fornecidos": "Refeições prontas e kits de cestas de alimentos",
                "locais_distribuicao_resumo": "Bairros Queimadinha e São João",
                "frequencia_atuacao": "Segundas, terças e quintas-feiras (conforme doações)",
                "quantidade_ofertada": "",
                "descricao": (
                    "Entidade representativa da comunidade surda de Feira de Santana que "
                    "promove inclusão social e entrega de refeições e cestas básicas."
                ),
                "ativa": True,
            },
            # Nº 11
            {
                "chave": "evangeliza_feira",
                "nome": "Projeto Evangeliza Feira",
                "sigla": "Evangeliza Feira",
                "natureza": Entidade.Natureza.RELIGIOSA,
                "eh_voluntaria": True,
                "endereco_sede": "Atuação itinerante — Zona Norte e Oeste",
                "bairro_base": "Pampalona / George Américo",
                "atende_na_sede": False,
                "itens_fornecidos": "Sopão solidário",
                "locais_distribuicao_resumo": (
                    "Pampalona, Sítio Novo, George Américo e Conjunto José Ronaldo"
                ),
                "frequencia_atuacao": "Quintas-feiras à noite",
                "quantidade_ofertada": "",
                "descricao": (
                    "Ação social cristã que leva sopão às quintas-feiras para comunidades "
                    "dos bairros Pampalona, Sítio Novo, George Américo e Conjunto José Ronaldo."
                ),
                "pendente_confirmacao": True,
                "observacoes_internas": (
                    "Item Nº 11 da planilha piloto: confirmar endereço da base de preparo "
                    "e se o atendimento nos 4 bairros ocorre simultaneamente ou em rodízio."
                ),
                "ativa": True,
            },
            # Nº 12
            {
                "chave": "prontos_para_servir",
                "nome": "Associação Filantrópica Prontos Para Servir",
                "sigla": "Prontos Para Servir",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua B (Vasp), nº 720 — George Américo",
                "bairro_base": "George Américo",
                "atende_na_sede": False,
                "itens_fornecidos": "Quentinhas e leite",
                "locais_distribuicao_resumo": "George Américo e Condomínios Asa Branca",
                "frequencia_atuacao": "Quartas, quintas e sextas-feiras",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação filantrópica com atuação no George Américo e nos "
                    "residenciais Asa Branca com entrega de quentinhas e leite."
                ),
                "pendente_confirmacao": True,
                "observacoes_internas": (
                    "Item Nº 12 da planilha piloto: logradouro normalizado de 'Vasyo' "
                    "para Rua B (antiga Vasp), nº 720 — George Américo; validar em campo."
                ),
                "ativa": True,
            },
            # Nº 13
            {
                "chave": "cooperede",
                "nome": "Cooperativa Rede de Produtoras da Bahia",
                "sigla": "COOPEREDE",
                "natureza": Entidade.Natureza.COOPERATIVA,
                "eh_voluntaria": False,
                "endereco_sede": "Rua Estrela da Bela Vista, nº 95 — Feira de Santana",
                "bairro_base": "Bela Vista / Subaé",
                "atende_na_sede": False,
                "itens_fornecidos": "Almoço e jantar",
                "locais_distribuicao_resumo": (
                    "ADELBA, Moita da Onça, Santa Rita e Lagoa da Negra"
                ),
                "frequencia_atuacao": "Terças, quartas e quintas-feiras",
                "quantidade_ofertada": "",
                "descricao": (
                    "Cooperativa de mulheres produtoras com atuação no preparo e "
                    "distribuição de almoço e jantar para comunidades urbanas e rurais."
                ),
                "ativa": True,
            },
            # Nº 14
            {
                "chave": "habitar_sertao",
                "nome": "Instituto de Promoção da Cidadania Habitar do Sertão",
                "sigla": "Habitar do Sertão",
                "natureza": Entidade.Natureza.INSTITUTO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Doutor Elpídio Nova, nº 913 — São João",
                "bairro_base": "São João",
                "atende_na_sede": False,
                "itens_fornecidos": "Almoço (marmitas)",
                "locais_distribuicao_resumo": (
                    "Tomba, Aviário, George Américo, Asa Branca, Campo do Gado Novo "
                    "e Novo Horizonte"
                ),
                "frequencia_atuacao": "Segunda a sexta-feira (5 dias por semana)",
                "quantidade_ofertada": "",
                "descricao": (
                    "Instituto de promoção da cidadania que atua cinco dias por semana "
                    "na oferta de almoços em seis bairros prioritários de Feira de Santana."
                ),
                "ativa": True,
            },
            # Nº 15
            {
                "chave": "jesus_caminho",
                "nome": "Associação Comunitária Jesus Cristo é o Caminho, a Verdade e a Vida",
                "sigla": "ACJCCVV",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Conjunto Feira X",
                "bairro_base": "Conjunto Feira X",
                "atende_na_sede": False,
                "itens_fornecidos": "Sopa e pão",
                "locais_distribuicao_resumo": "Conjunto Feira X e adjacências",
                "frequencia_atuacao": "Sábados e domingos",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação comunitária focada no atendimento de fim de semana com "
                    "distribuição de sopa e pão no Conjunto Feira X e adjacências."
                ),
                "ativa": True,
            },
            # Nº 16
            {
                "chave": "famba",
                "nome": "Federação das Associações de Moradores — FAMBA",
                "sigla": "FAMBA",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Articulação nos Residenciais Minha Casa Minha Vida",
                "bairro_base": "Residenciais MCMV",
                "atende_na_sede": False,
                "itens_fornecidos": "Sopa, mingau e cestas básicas",
                "locais_distribuicao_resumo": (
                    "Conjuntos e Residenciais Minha Casa Minha Vida (MCMV)"
                ),
                "frequencia_atuacao": "Conforme campanhas e ações articuladas",
                "quantidade_ofertada": "",
                "descricao": (
                    "Federação comunitária que articula ações de sopão, mingau e cestas "
                    "básicas junto a associações de moradores dos residenciais MCMV."
                ),
                "ativa": True,
            },
            # Nº 17
            {
                "chave": "pedra_ferrada",
                "nome": "Associação Comunitária Rural de Pedra Ferrada e Adjacências",
                "sigla": "Associação Pedra Ferrada",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Eva, nº 30 — Povoado de Pedra Ferrada",
                "bairro_base": "Pedra Ferrada",
                "atende_na_sede": True,
                "itens_fornecidos": "Almoço comunitário",
                "locais_distribuicao_resumo": (
                    "Sede da Associação (Pedra Ferrada) e Fazenda Urbana"
                ),
                "frequencia_atuacao": "Segundas, terças e quartas-feiras",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação comunitária rural que oferta almoço na própria sede em "
                    "Pedra Ferrada e em articulação com a Fazenda Urbana."
                ),
                "ativa": True,
            },
            # Nº 18
            {
                "chave": "vila_feliz",
                "nome": "Associação Comunitária Rural de Vila Feliz",
                "sigla": "Associação Vila Feliz",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Povoado de Vila Feliz — Distrito de Tiquaruçu",
                "bairro_base": "Tiquaruçu (Vila Feliz)",
                "atende_na_sede": True,
                "itens_fornecidos": "Refeições completas (almoço comunitário)",
                "locais_distribuicao_resumo": (
                    "Comunidade rural de Vila Feliz (Distrito de Tiquaruçu)"
                ),
                "frequencia_atuacao": "Quartas, quintas e sextas-feiras",
                "quantidade_ofertada": "116 refeições",
                "descricao": (
                    "Associação comunitária rural do Distrito de Tiquaruçu que prepara "
                    "e distribui 116 refeições por ação na comunidade de Vila Feliz."
                ),
                "ativa": True,
            },
            # Nº 19
            {
                "chave": "habitar_bahia",
                "nome": "Instituto Habitar Bahia",
                "sigla": "Habitar Bahia",
                "natureza": Entidade.Natureza.INSTITUTO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Tenente Marcelo Marchesini, nº 90 — Mangabeira",
                "bairro_base": "Mangabeira",
                "atende_na_sede": False,
                "itens_fornecidos": "Marmitas, kits alimentares e cestas básicas",
                "locais_distribuicao_resumo": (
                    "Mangabeira, Conceição, Pedra do Descanso, Conjunto Feira VII, "
                    "Aviário, Chácara São Cosme e rede parceira (igrejas, terreiros, "
                    "núcleos, associações e coletivos)"
                ),
                "frequencia_atuacao": "Terças, quartas e quintas-feiras",
                "quantidade_ofertada": "",
                "descricao": (
                    "Instituto sediado na Mangabeira que atua em rede com coletivos, "
                    "terreiros, igrejas e associações na entrega de marmitas e cestas básicas."
                ),
                "ativa": True,
            },
            # Nº 20
            {
                "chave": "conjunto_alvorada",
                "nome": "Associação de Moradores do Conjunto Alvorada",
                "sigla": "Conjunto Alvorada",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Avenida Homero Figueiredo, nº 49 — Conjunto Alvorada (Gabriela)",
                "bairro_base": "Gabriela / Conjunto Alvorada",
                "atende_na_sede": True,
                "itens_fornecidos": "Leite (PAA), cestas básicas e sopa em parceria",
                "locais_distribuicao_resumo": (
                    "Na sede da Associação atendendo Conjunto Alvorada, Residencial "
                    "Tangará, Solar da Princesa e comunidades do entorno"
                ),
                "frequencia_atuacao": "Conforme entregas do PAA e ações em parceria",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação de moradores na Gabriela que realiza distribuição de "
                    "leite do PAA, cestas básicas e sopão em parceria para conjuntos vizinhos."
                ),
                "observacoes_internas": (
                    "Item Nº 20 da planilha piloto: associação informou depender do PAA "
                    "Leite e de parcerias externas para ampliar a regularidade semanal."
                ),
                "ativa": True,
            },
            # Nº 21
            {
                "chave": "iefa",
                "nome": "Instituto de Educação Ferreira Alves",
                "sigla": "IEFA",
                "natureza": Entidade.Natureza.INSTITUTO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Araçás — Conjunto Feira VII / Tomba",
                "bairro_base": "Conjunto Feira VII / Tomba",
                "atende_na_sede": True,
                "itens_fornecidos": "Quentinhas variadas",
                "locais_distribuicao_resumo": "Na própria sede da instituição (Conjunto Feira VII)",
                "frequencia_atuacao": "3 dias ou mais por semana (conforme insumos)",
                "quantidade_ofertada": "",
                "descricao": (
                    "Instituto social e educacional que prepara e distribui quentinhas "
                    "variadas na própria sede no Conjunto Feira VII."
                ),
                "ativa": True,
            },
            # Nº 22
            {
                "chave": "argemira",
                "nome": "Fundação Cultural Argemira de Oliveira",
                "sigla": "Fundação Argemira",
                "natureza": Entidade.Natureza.INSTITUTO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Jardim Recreio — Limoeiro",
                "bairro_base": "Limoeiro",
                "atende_na_sede": True,
                "itens_fornecidos": "Cestas básicas e comidas tradicionais e afro-brasileiras",
                "locais_distribuicao_resumo": (
                    "Na sede (Limoeiro), bairros próximos e apoio solidário regional"
                ),
                "frequencia_atuacao": "Conforme calendário cultural e arrecadações",
                "quantidade_ofertada": "",
                "descricao": (
                    "Fundação cultural no bairro Limoeiro voltada à preservação afro-brasileira "
                    "e à partilha solidária de cestas básicas e comidas tradicionais."
                ),
                "ativa": True,
            },
            # Nº 23
            {
                "chave": "renova_me",
                "nome": "Igreja Renova-me Church",
                "sigla": "Renova-me",
                "natureza": Entidade.Natureza.RELIGIOSA,
                "eh_voluntaria": True,
                "endereco_sede": "Avenida Nóide Cerqueira — Bairro SIM",
                "bairro_base": "SIM",
                "atende_na_sede": False,
                "itens_fornecidos": "Sopão, mingau e pães com ovos",
                "locais_distribuicao_resumo": (
                    "UNACON (segunda pela manhã) e UPAs, Hospital Estadual da Criança "
                    "(HEC) e vias públicas (quinta-feira à noite)"
                ),
                "frequencia_atuacao": "Segundas-feiras (manhã) e quintas-feiras (noite)",
                "quantidade_ofertada": "",
                "descricao": (
                    "Comunidade cristã que realiza acolhimento alimentar na UNACON às "
                    "segundas pela manhã e rota noturna nas UPAs, HEC e ruas às quintas."
                ),
                "ativa": True,
            },
            # Nº 24
            {
                "chave": "luz_e_harmonia",
                "nome": "Sociedade Espírita Luz e Harmonia",
                "sigla": "Luz e Harmonia",
                "natureza": Entidade.Natureza.RELIGIOSA,
                "eh_voluntaria": True,
                "endereco_sede": "Rua Doutor Sabino Silva, nº 1217 — Ponto Central",
                "bairro_base": "Ponto Central",
                "atende_na_sede": False,
                "itens_fornecidos": "Sopão solidário",
                "locais_distribuicao_resumo": (
                    "Vias públicas e área externa de hospital e UPA"
                ),
                "frequencia_atuacao": "Sábados e domingos",
                "quantidade_ofertada": "",
                "descricao": (
                    "Casa espírita sediada no Ponto Central que distribui sopão aos "
                    "sábados e domingos em vias públicas e entradas de unidades de saúde."
                ),
                "ativa": True,
            },
            # Nº 25
            {
                "chave": "ascomga",
                "nome": "Associação Comunitária do George Américo",
                "sigla": "ASCOMGA",
                "natureza": Entidade.Natureza.ASSOCIACAO,
                "eh_voluntaria": True,
                "endereco_sede": "Rua N1, Pouso Alegre, nº 70 — George Américo",
                "bairro_base": "George Américo",
                "atende_na_sede": True,
                "itens_fornecidos": "Jantar, sopa e farofa de cuscuz",
                "locais_distribuicao_resumo": (
                    "Na própria sede da associação (Rua N1, nº 70 — George Américo)"
                ),
                "frequencia_atuacao": "Quartas e sextas-feiras à noite",
                "quantidade_ofertada": "",
                "descricao": (
                    "Associação comunitária do George Américo que oferta jantar, sopa "
                    "e farofa de cuscuz às quartas e sextas-feiras na própria sede."
                ),
                "ativa": True,
            },
        ]

        entidades_map = {}
        for item in entidades_dados:
            dados_copia = dict(item)
            chave = dados_copia.pop("chave")
            ent, _ = Entidade.objects.update_or_create(
                nome=dados_copia["nome"],
                defaults=dados_copia,
            )
            entidades_map[chave] = ent

        locais_dados = [
            # Unidades Públicas de Saúde (UPAs, Hospitais e UNACON)
            {
                "chave": "hgca",
                "nome": "Hospital Geral Clériston Andrade (HGCA)",
                "tipo": LocalAtuacao.TipoLocal.HOSPITAL,
                "bairro": "Jardim Cruzeiro",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Av. Eduardo Fróes da Mota — Área externa de acompanhantes",
                "latitude": Decimal("-12.238920"),
                "longitude": Decimal("-38.972680"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Segundas, terças, sextas e domingos à noite sem equipe fixa",
                "observacoes_publicas": "Alto fluxo de acompanhantes do interior aguardando atendimento.",
            },
            {
                "chave": "upa_cleriston",
                "nome": "UPA Estadual (Anexa ao Clériston Andrade)",
                "tipo": LocalAtuacao.TipoLocal.UPA,
                "bairro": "Jardim Cruzeiro",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Complexo Clériston Andrade — Recepção externa da UPA e IEC",
                "latitude": Decimal("-12.239650"),
                "longitude": Decimal("-38.973420"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
                "observacoes_publicas": "Atendida às quartas, quintas e domingos à noite.",
            },
            {
                "chave": "hec",
                "nome": "Hospital Estadual da Criança (HEC)",
                "tipo": LocalAtuacao.TipoLocal.HOSPITAL,
                "bairro": "Jardim Cruzeiro",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Av. Eduardo Fróes da Mota — Acesso externo de acompanhantes",
                "latitude": Decimal("-12.237480"),
                "longitude": Decimal("-38.971850"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "unacon",
                "nome": "UNACON — Unidade de Alta Complexidade em Oncologia",
                "tipo": LocalAtuacao.TipoLocal.HOSPITAL,
                "bairro": "Jardim Cruzeiro",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Área externa de acolhimento a pacientes oncológicos e acompanhantes",
                "latitude": Decimal("-12.238150"),
                "longitude": Decimal("-38.970920"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "upa_mangabeira",
                "nome": "UPA Estadual da Mangabeira",
                "tipo": LocalAtuacao.TipoLocal.UPA,
                "bairro": "Mangabeira",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Recepção externa da UPA Mangabeira",
                "latitude": Decimal("-12.221450"),
                "longitude": Decimal("-38.953120"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Coberta às quintas à noite; faltam equipes nas demais noites",
            },
            {
                "chave": "upa_queimadinha",
                "nome": "UPA Municipal da Queimadinha",
                "tipo": LocalAtuacao.TipoLocal.UPA,
                "bairro": "Queimadinha",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Rua Intendente Abdon — Área externa da UPA",
                "latitude": Decimal("-12.273810"),
                "longitude": Decimal("-38.961450"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Sem equipe fixa cadastrada nos turnos noturnos",
                "observacoes_publicas": "Unidade prioritária para articulação de sopão/mingau noturno.",
            },
            # Sedes Comunitárias, Bairros e Condomínios Urbanos
            {
                "chave": "lagoa_subae",
                "nome": "Parque Lagoa Subaé — Ponto Comunitário",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Parque Lagoa Subaé",
                "regiao": LocalAtuacao.Regiao.LESTE,
                "endereco_referencia": "Núcleo comunitário do Parque Lagoa Subaé",
                "latitude": Decimal("-12.244800"),
                "longitude": Decimal("-38.938900"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "conceicao",
                "nome": "Bairro Conceição — Ação Comunitária",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Conceição",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Pontos comunitários do Bairro Conceição",
                "latitude": Decimal("-12.228600"),
                "longitude": Decimal("-38.943200"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "aeroporto_alto_rosario",
                "nome": "Santo Antônio dos Prazeres (Aeroporto) e Alto do Rosário",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Santo Antônio dos Prazeres",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Comunidades do Aeroporto e Alto do Rosário",
                "latitude": Decimal("-12.208900"),
                "longitude": Decimal("-38.926500"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "sede_odunge",
                "nome": "Sede Núcleo Quilombola Odungê — Campo Limpo",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Campo Limpo",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Rua Senai, nº 127-B — Campo Limpo (atende Novo Horizonte e Pé de Serra)",
                "latitude": Decimal("-12.226400"),
                "longitude": Decimal("-38.979800"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Oferta condicionada à chegada de remessas do PAA e doações",
            },
            {
                "chave": "sede_feira_ix",
                "nome": "Sede Associação de Moradores — Conjunto Feira IX",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Calumbi",
                "regiao": LocalAtuacao.Regiao.OESTE,
                "endereco_referencia": "Rua E, nº 32-A — Conjunto Feira IX (Calumbi)",
                "latitude": Decimal("-12.254200"),
                "longitude": Decimal("-38.993600"),
                "concentracao_estimada": LocalAtuacao.Concentracao.CRITICA,
                "necessita_assistencia_urgente": False,
                "observacoes_publicas": "Referência comunitária com distribuição de 200 refeições por dia de ação.",
            },
            {
                "chave": "feira_x",
                "nome": "Conjunto Feira X e Adjacências",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Conjunto Feira X",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Praças e vias comunitárias do Conjunto Feira X",
                "latitude": Decimal("-12.288900"),
                "longitude": Decimal("-38.983400"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "sede_vamos_cuidar",
                "nome": "Sede Vamos Cuidar de Você — Jardim Acácia",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Jardim Acácia",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Rua Papa João XXIII, nº 1008 — Jardim Acácia",
                "latitude": Decimal("-12.275900"),
                "longitude": Decimal("-38.953700"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "condominio_vida_nova",
                "nome": "Condomínio Vida Nova Aviário (Conviva)",
                "tipo": LocalAtuacao.TipoLocal.CONDOMINIO,
                "bairro": "Aviário",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Condomínio Vida Nova Aviário — Setor Residencial",
                "latitude": Decimal("-12.302600"),
                "longitude": Decimal("-38.946800"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Precisa de insumos contínuos e cobertura aos sábados e domingos",
            },
            {
                "chave": "sede_asfs_queimadinha",
                "nome": "Sede ASFS — Queimadinha e São João",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Queimadinha",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Rua da Concórdia, nº 265-C — Queimadinha",
                "latitude": Decimal("-12.269800"),
                "longitude": Decimal("-38.958900"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "sede_ascomga",
                "nome": "Sede ASCOMGA — George Américo",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "George Américo",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Rua N1, Pouso Alegre, nº 70 — George Américo",
                "latitude": Decimal("-12.216800"),
                "longitude": Decimal("-38.969400"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "george_americo_asa_branca",
                "nome": "George Américo e Condomínios Asa Branca",
                "tipo": LocalAtuacao.TipoLocal.CONDOMINIO,
                "bairro": "Asa Branca",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Rua B (Vasp), nº 720 e Residenciais Asa Branca",
                "latitude": Decimal("-12.209400"),
                "longitude": Decimal("-38.974200"),
                "concentracao_estimada": LocalAtuacao.Concentracao.CRITICA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "pampalona_jose_ronaldo",
                "nome": "Pampalona, Sítio Novo e Conjunto José Ronaldo",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Pampalona",
                "regiao": LocalAtuacao.Regiao.OESTE,
                "endereco_referencia": "Eixo comunitário Pampalona — Sítio Novo — José Ronaldo",
                "latitude": Decimal("-12.231500"),
                "longitude": Decimal("-38.996500"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "tomba_campo_gado",
                "nome": "Tomba e Campo do Gado Novo",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Tomba",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Comunidades do Tomba e Campo do Gado Novo",
                "latitude": Decimal("-12.293500"),
                "longitude": Decimal("-38.967200"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "sede_iefa_feira_vii",
                "nome": "Sede IEFA — Conjunto Feira VII",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Conjunto Feira VII",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Rua Araçás — Conjunto Feira VII / Tomba",
                "latitude": Decimal("-12.285600"),
                "longitude": Decimal("-38.963100"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "mangabeira_pedra_descanso",
                "nome": "Mangabeira, Pedra do Descanso e Chácara São Cosme",
                "tipo": LocalAtuacao.TipoLocal.COMUNIDADE,
                "bairro": "Mangabeira",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Rua Tenente Marcelo Marchesini, nº 90 e núcleos parceiros",
                "latitude": Decimal("-12.223800"),
                "longitude": Decimal("-38.949500"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "sede_alvorada_gabriela",
                "nome": "Sede Conjunto Alvorada, Tangará e Solar da Princesa",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Gabriela",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Av. Homero Figueiredo, nº 49 — Conjunto Alvorada (Gabriela)",
                "latitude": Decimal("-12.218300"),
                "longitude": Decimal("-38.985400"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Sem agenda semanal fixa — precisa de parceiros e insumos regulares",
                "observacoes_publicas": "Atende Alvorada, Tangará e Solar da Princesa conforme entregas do PAA.",
            },
            {
                "chave": "sede_argemira_limoeiro",
                "nome": "Sede Fundação Cultural Argemira de Oliveira — Limoeiro",
                "tipo": LocalAtuacao.TipoLocal.SEDE,
                "bairro": "Limoeiro",
                "regiao": LocalAtuacao.Regiao.SUL,
                "endereco_referencia": "Rua Jardim Recreio — Bairro Limoeiro",
                "latitude": Decimal("-12.289200"),
                "longitude": Decimal("-38.921500"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Ações conforme arrecadação — busca apoio para agenda semanal",
            },
            {
                "chave": "residenciais_mcmv_famba",
                "nome": "Residenciais Minha Casa Minha Vida — Articulação FAMBA",
                "tipo": LocalAtuacao.TipoLocal.CONDOMINIO,
                "bairro": "Conceição / Asa Branca",
                "regiao": LocalAtuacao.Regiao.NORTE,
                "endereco_referencia": "Conjuntos habitacionais Minha Casa Minha Vida",
                "latitude": Decimal("-12.203500"),
                "longitude": Decimal("-38.956200"),
                "concentracao_estimada": LocalAtuacao.Concentracao.CRITICA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Demanda contínua por sopão, mingau e cestas básicas regulares",
            },
            {
                "chave": "vias_centro",
                "nome": "Vias Públicas do Centro — Rota Solidária Noturna",
                "tipo": LocalAtuacao.TipoLocal.VIADUTO,
                "bairro": "Centro",
                "regiao": LocalAtuacao.Regiao.CENTRO,
                "endereco_referencia": "Entorno da Av. Getúlio Vargas, Rodoviária e praças centrais",
                "latitude": Decimal("-12.258400"),
                "longitude": Decimal("-38.961200"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            # Distritos e Comunidades Rurais
            {
                "chave": "pedra_ferrada_rural",
                "nome": "Povoado de Pedra Ferrada e Fazenda Urbana",
                "tipo": LocalAtuacao.TipoLocal.ZONA_RURAL,
                "bairro": "Pedra Ferrada",
                "regiao": LocalAtuacao.Regiao.DISTRITO,
                "endereco_referencia": "Rua Eva, nº 30 — Povoado de Pedra Ferrada",
                "latitude": Decimal("-12.248500"),
                "longitude": Decimal("-38.894200"),
                "concentracao_estimada": LocalAtuacao.Concentracao.MEDIA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "vila_feliz_tiquarucu",
                "nome": "Povoado de Vila Feliz — Distrito de Tiquaruçu",
                "tipo": LocalAtuacao.TipoLocal.ZONA_RURAL,
                "bairro": "Tiquaruçu",
                "regiao": LocalAtuacao.Regiao.DISTRITO,
                "endereco_referencia": "Comunidade Rural de Vila Feliz — Tiquaruçu",
                "latitude": Decimal("-12.164200"),
                "longitude": Decimal("-38.902500"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
                "observacoes_publicas": "Atendimento comunitário de 116 refeições por dia de ação.",
            },
            {
                "chave": "adelba_moita_onca",
                "nome": "ADELBA, Moita da Onça, Santa Rita e Lagoa da Negra",
                "tipo": LocalAtuacao.TipoLocal.ZONA_RURAL,
                "bairro": "Zona Rural / Subaé",
                "regiao": LocalAtuacao.Regiao.DISTRITO,
                "endereco_referencia": "Comunidades rurais de Moita da Onça, Santa Rita e Lagoa da Negra",
                "latitude": Decimal("-12.192400"),
                "longitude": Decimal("-38.911800"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": False,
            },
            {
                "chave": "maria_quiteria_lagoa_grande",
                "nome": "Distrito de Maria Quitéria — Lagoa Grande e São José",
                "tipo": LocalAtuacao.TipoLocal.ZONA_RURAL,
                "bairro": "Maria Quitéria",
                "regiao": LocalAtuacao.Regiao.DISTRITO,
                "endereco_referencia": "Povoados de Lagoa Grande e São José",
                "latitude": Decimal("-12.159800"),
                "longitude": Decimal("-38.965400"),
                "concentracao_estimada": LocalAtuacao.Concentracao.ALTA,
                "necessita_assistencia_urgente": True,
                "turnos_desassistidos": "Produção COOBFES e entregas PAA em confirmação de calendário fixo",
            },
        ]

        locais_map = {}
        for item in locais_dados:
            dados_copia = dict(item)
            chave = dados_copia.pop("chave")
            loc, _ = LocalAtuacao.objects.update_or_create(
                nome=dados_copia["nome"],
                defaults=dados_copia,
            )
            locais_map[chave] = loc

        D = AgendaAcao.DiaSemana
        T = AgendaAcao.Turno
        A = AgendaAcao.TipoAlimentacao

        agendas_dados = []

        def agendar(
            ent_k: str,
            loc_k: str,
            dias: list[int],
            turno: str,
            inicio: time,
            fim: time,
            tipo_alim: str,
            detalhe: str,
            porcoes: int,
        ):
            for dia in dias:
                agendas_dados.append(
                    {
                        "entidade": entidades_map[ent_k],
                        "local": locais_map[loc_k],
                        "frequencia": AgendaAcao.Frequencia.SEMANAL,
                        "dia_semana": dia,
                        "turno": turno,
                        "horario_inicio": inicio,
                        "horario_fim": fim,
                        "tipo_alimentacao": tipo_alim,
                        "itens_detalhe": detalhe,
                        "refeicoes_estimadas": porcoes,
                    }
                )

        # Nº 2 — Associação Um Projeto Para Todos: Terça, quinta e sexta (Quentinhas em Lagoa Subaé)
        agendar(
            "projeto_para_todos",
            "lagoa_subae",
            [D.TERCA, D.QUINTA, D.SEXTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Distribuição de quentinhas no Parque Lagoa Subaé",
            80,
        )

        # Nº 3 — Conect Vida: Seg, ter e qui (Almoço) + Quinta (Jantar) em Conceição e Aeroporto/Alto do Rosário
        agendar(
            "conect_vida",
            "conceicao",
            [D.SEGUNDA, D.TERCA, D.QUINTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço comunitário (quentinhas) — Conceição",
            90,
        )
        agendar(
            "conect_vida",
            "aeroporto_alto_rosario",
            [D.TERCA, D.QUINTA],
            T.TARDE,
            time(12, 30),
            time(14, 0),
            A.MARMITA,
            "Entrega de quentinhas — Aeroporto e Alto do Rosário",
            70,
        )
        agendar(
            "conect_vida",
            "conceicao",
            [D.QUINTA],
            T.NOITE,
            time(19, 0),
            time(20, 30),
            A.MARMITA,
            "Jantar solidário de quinta-feira — Conceição",
            85,
        )

        # Nº 5 — Associação Conjunto Feira IX: Terça, quarta e quinta na sede (200 refeições!)
        agendar(
            "feira_ix",
            "sede_feira_ix",
            [D.TERCA, D.QUARTA, D.QUINTA],
            T.TARDE,
            time(12, 0),
            time(14, 0),
            A.MARMITA,
            "Almoço, jantar e lanches na sede (200 refeições ofertadas)",
            200,
        )

        # Nº 6 — Grupo de Voluntários Doação: Quarta à noite em MÚLTIPLOS locais no mesmo turno!
        agendar(
            "voluntarios_doacao",
            "upa_cleriston",
            [D.QUARTA],
            T.NOITE,
            time(19, 30),
            time(20, 20),
            A.SOPAO_MINGAU,
            "1ª parada: mingau, sopa, pão, cuscuz, café, chá e suco (UPA e IEC)",
            75,
        )
        agendar(
            "voluntarios_doacao",
            "hgca",
            [D.QUARTA],
            T.NOITE,
            time(20, 30),
            time(21, 15),
            A.SOPAO_MINGAU,
            "2ª parada: área externa do Hospital Geral Clériston Andrade",
            85,
        )
        agendar(
            "voluntarios_doacao",
            "vias_centro",
            [D.QUARTA],
            T.NOITE,
            time(21, 30),
            time(22, 30),
            A.SOPAO_MINGAU,
            "3ª parada: pessoas em situação de rua em vias públicas",
            60,
        )

        # Nº 7 — Grupo Vamos Cuidar de Você: Segunda a sexta na sede
        agendar(
            "vamos_cuidar",
            "sede_vamos_cuidar",
            [D.SEGUNDA, D.TERCA, D.QUARTA, D.QUINTA, D.SEXTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço, frutas e lanches na sede",
            65,
        )

        # Nº 9 — Conviva Aviário: Segunda, quarta e quinta no Condomínio Vida Nova Aviário
        agendar(
            "conviva_aviario",
            "condominio_vida_nova",
            [D.SEGUNDA, D.QUARTA, D.QUINTA],
            T.TARDE,
            time(12, 30),
            time(14, 0),
            A.MARMITA,
            "Refeições prontas e kits de alimentos (conforme arrecadação)",
            60,
        )

        # Nº 10 — ASFS: Segunda, terça e quinta na Queimadinha e São João
        agendar(
            "asfs",
            "sede_asfs_queimadinha",
            [D.SEGUNDA, D.TERCA, D.QUINTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.CESTA_ALIMENTOS,
            "Refeições prontas e kits de cestas de alimentos (Queimadinha e São João)",
            55,
        )

        # Nº 11 — Projeto Evangeliza Feira: Quintas à noite (Sopão em múltiplos bairros)
        agendar(
            "evangeliza_feira",
            "pampalona_jose_ronaldo",
            [D.QUINTA],
            T.NOITE,
            time(19, 30),
            time(20, 45),
            A.SOPAO,
            "Sopão solidário — Pampalona, Sítio Novo e Conjunto José Ronaldo",
            90,
        )
        agendar(
            "evangeliza_feira",
            "george_americo_asa_branca",
            [D.QUINTA],
            T.NOITE,
            time(20, 45),
            time(21, 45),
            A.SOPAO,
            "Sopão solidário — George Américo",
            80,
        )

        # Nº 12 — Associação Filantrópica Prontos Para Servir: Quarta, quinta e sexta
        agendar(
            "prontos_para_servir",
            "george_americo_asa_branca",
            [D.QUARTA, D.QUINTA, D.SEXTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Quentinhas e leite — George Américo e Condomínios Asa Branca",
            90,
        )

        # Nº 13 — COOPEREDE: Terça, quarta e quinta (Almoço e jantar)
        agendar(
            "cooperede",
            "adelba_moita_onca",
            [D.TERCA, D.QUARTA, D.QUINTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço comunitário — ADELBA, Moita da Onça, Santa Rita e Lagoa da Negra",
            100,
        )
        agendar(
            "cooperede",
            "adelba_moita_onca",
            [D.TERCA, D.QUARTA, D.QUINTA],
            T.NOITE,
            time(18, 30),
            time(20, 0),
            A.MARMITA,
            "Jantar comunitário — ADELBA, Moita da Onça, Santa Rita e Lagoa da Negra",
            80,
        )

        # Nº 14 — Instituto Habitar do Sertão: 5 dias por semana (Seg a Sex — Almoço)
        agendar(
            "habitar_sertao",
            "tomba_campo_gado",
            [D.SEGUNDA, D.QUINTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço solidário — Tomba e Campo do Gado Novo",
            85,
        )
        agendar(
            "habitar_sertao",
            "george_americo_asa_branca",
            [D.TERCA, D.SEXTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço solidário — George Américo e Asa Branca",
            85,
        )
        agendar(
            "habitar_sertao",
            "condominio_vida_nova",
            [D.QUARTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço solidário — Aviário e Novo Horizonte",
            85,
        )

        # Nº 15 — Associação Jesus Cristo é o Caminho: Sábado e domingo (Sopa e pão no Feira X)
        agendar(
            "jesus_caminho",
            "feira_x",
            [D.SABADO, D.DOMINGO],
            T.NOITE,
            time(19, 0),
            time(20, 30),
            A.SOPAO,
            "Sopa e pão no Conjunto Feira X e adjacências",
            90,
        )

        # Nº 17 — Associação Rural de Pedra Ferrada: Segunda, terça e quarta
        agendar(
            "pedra_ferrada",
            "pedra_ferrada_rural",
            [D.SEGUNDA, D.TERCA, D.QUARTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço na sede da Associação (Pedra Ferrada) e Fazenda Urbana",
            75,
        )

        # Nº 18 — Associação Rural de Vila Feliz: Quarta, quinta e sexta (116 refeições!)
        agendar(
            "vila_feliz",
            "vila_feliz_tiquarucu",
            [D.QUARTA, D.QUINTA, D.SEXTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Almoço comunitário completo na Vila Feliz (116 refeições)",
            116,
        )

        # Nº 19 — Instituto Habitar Bahia: Terça, quarta e quinta
        agendar(
            "habitar_bahia",
            "mangabeira_pedra_descanso",
            [D.TERCA, D.QUARTA, D.QUINTA],
            T.TARDE,
            time(12, 0),
            time(14, 0),
            A.MARMITA,
            "Marmitas, kits alimentares e cestas — Mangabeira, Pedra do Descanso e São Cosme",
            110,
        )
        agendar(
            "habitar_bahia",
            "conceicao",
            [D.TERCA],
            T.TARDE,
            time(12, 30),
            time(14, 0),
            A.MARMITA,
            "Entrega em rede parceira — Bairro Conceição",
            70,
        )
        agendar(
            "habitar_bahia",
            "sede_iefa_feira_vii",
            [D.QUINTA],
            T.TARDE,
            time(12, 30),
            time(14, 0),
            A.CESTA_ALIMENTOS,
            "Apoio em rede — Conjunto Feira VII e Aviário",
            65,
        )

        # Nº 21 — IEFA: 3 dias por semana na própria instituição (Seg, Qua, Sex)
        agendar(
            "iefa",
            "sede_iefa_feira_vii",
            [D.SEGUNDA, D.QUARTA, D.SEXTA],
            T.TARDE,
            time(12, 0),
            time(13, 30),
            A.MARMITA,
            "Quentinhas variadas servidas na própria sede do IEFA",
            75,
        )

        # Nº 23 — Igreja Renova-me Church: Segunda manhã (UNACON) + Quinta noite (HEC, UPAs e rua)
        agendar(
            "renova_me",
            "unacon",
            [D.SEGUNDA],
            T.MANHA,
            time(7, 30),
            time(9, 0),
            A.CAFE_LANCHE,
            "Mingau e pães com ovos para pacientes e acompanhantes na UNACON",
            80,
        )
        agendar(
            "renova_me",
            "hec",
            [D.QUINTA],
            T.NOITE,
            time(19, 30),
            time(20, 30),
            A.SOPAO_MINGAU,
            "1ª parada de quinta: sopão e mingau no Hospital Estadual da Criança (HEC)",
            75,
        )
        agendar(
            "renova_me",
            "upa_cleriston",
            [D.QUINTA],
            T.NOITE,
            time(20, 35),
            time(21, 15),
            A.SOPAO_MINGAU,
            "2ª parada de quinta: sopão e mingau na UPA Clériston Andrade",
            70,
        )
        agendar(
            "renova_me",
            "upa_mangabeira",
            [D.QUINTA],
            T.NOITE,
            time(21, 20),
            time(22, 15),
            A.SOPAO_MINGAU,
            "3ª parada de quinta: sopão e mingau na UPA Mangabeira e vias públicas",
            65,
        )

        # Nº 24 — Sociedade Espírita Luz e Harmonia: Sábado e domingo (Sopão em rua, hospital e UPA)
        agendar(
            "luz_e_harmonia",
            "vias_centro",
            [D.SABADO, D.DOMINGO],
            T.NOITE,
            time(19, 0),
            time(20, 15),
            A.SOPAO,
            "Sopão solidário em vias públicas de Feira de Santana",
            80,
        )
        agendar(
            "luz_e_harmonia",
            "hgca",
            [D.SABADO],
            T.NOITE,
            time(20, 20),
            time(21, 15),
            A.SOPAO,
            "Sopão na entrada externa do Hospital Geral Clériston Andrade",
            70,
        )
        agendar(
            "luz_e_harmonia",
            "upa_cleriston",
            [D.DOMINGO],
            T.NOITE,
            time(20, 20),
            time(21, 15),
            A.SOPAO,
            "Sopão na entrada externa da UPA Clériston Andrade",
            70,
        )

        # Nº 25 — ASCOMGA: Quarta e sexta à noite na sede (Jantar, sopa e farofa de cuscuz)
        agendar(
            "ascomga",
            "sede_ascomga",
            [D.QUARTA, D.SEXTA],
            T.NOITE,
            time(19, 0),
            time(20, 30),
            A.SOPAO,
            "Jantar, sopa e farofa de cuscuz na sede da ASCOMGA (Rua N1, nº 70)",
            95,
        )

        for ag in agendas_dados:
            AgendaAcao.objects.update_or_create(
                entidade=ag["entidade"],
                local=ag["local"],
                frequencia=ag["frequencia"],
                dia_semana=ag["dia_semana"],
                data_especifica=None,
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

        total_ativas = Entidade.objects.filter(ativa=True).count()
        total_pendentes = Entidade.objects.filter(pendente_confirmacao=True).count()
        self.stdout.write(
            self.style.SUCCESS(
                f"Cadastro oficial Feira de Santana concluído: "
                f"{Entidade.objects.count()} entidades ({total_ativas} ativas, "
                f"{total_pendentes} com conferência sinalizada), "
                f"{LocalAtuacao.objects.count()} locais e "
                f"{AgendaAcao.objects.count()} agendas semanais."
            )
        )
