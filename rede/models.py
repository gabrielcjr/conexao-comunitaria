"""
Modelos principais da Conexão Comunitária (Feira de Santana - BA).

Projetado com minimização de dados (LGPD): armazena apenas informações básicas e
institucionais das entidades, locais públicos/comunitários e agendas de atuação.
"""

import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.text import slugify

CPF_REGEX = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")


def validar_sem_cpf_lgpd(valor: str):
    """Impede o cadastro acidental de CPF em campos públicos (proteção LGPD)."""
    if valor and CPF_REGEX.search(valor):
        raise ValidationError(
            "Por conformidade com a LGPD, não inclua números de CPF ou documentos "
            "pessoais nos campos públicos."
        )


def gerar_slug_unico(
    model_cls, texto_base: str, pk_atual=None, max_len: int = 160
) -> str:
    base = slugify(texto_base)[: max_len - 10] or "item"
    candidato = base
    contador = 2
    qs = model_cls.objects.all()
    if pk_atual:
        qs = qs.exclude(pk=pk_atual)
    while qs.filter(slug=candidato).exists():
        candidato = f"{base}-{contador}"
        contador += 1
    return candidato


class Entidade(models.Model):
    class Natureza(models.TextChoices):
        VOLUNTARIA = "VOLUNTARIA", "Grupo / Projeto Voluntário"
        ASSOCIACAO = "ASSOCIACAO", "Associação Comunitária / Filantrópica"
        ONG = "ONG", "ONG / Organização Social"
        INSTITUTO = "INSTITUTO", "Instituto / Fundação"
        COOPERATIVA = "COOPERATIVA", "Cooperativa / Economia Solidária"
        RELIGIOSA = "RELIGIOSA", "Instituição Religiosa / Ação Social"
        INICIATIVA_PRIVADA = "INICIATIVA_PRIVADA", "Iniciativa Social / Não Voluntária"
        PODER_PUBLICO = "PODER_PUBLICO", "Programa / Apoio Institucional"

    nome = models.CharField("Nome da Entidade", max_length=180, unique=True)
    sigla = models.CharField(
        "Sigla ou Nome Curto",
        max_length=40,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: ASFS, ASCOMGA, COOPEREDE, Renova-me.",
    )
    slug = models.SlugField("Slug", max_length=190, unique=True, blank=True)
    natureza = models.CharField(
        "Natureza da Iniciativa",
        max_length=30,
        choices=Natureza.choices,
        default=Natureza.ASSOCIACAO,
    )
    eh_voluntaria = models.BooleanField(
        "Trabalho Voluntário",
        default=True,
        help_text="Indica se a atuação é conduzida majoritariamente de forma voluntária.",
    )
    descricao = models.TextField(
        "Apresentação Breve",
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Resumo público do trabalho realizado. Evite dados pessoais (LGPD).",
    )
    itens_fornecidos = models.CharField(
        "Tipo de Alimento que Oferta",
        max_length=240,
        help_text="Ex.: Quentinhas, almoço, jantar, sopa, mingau, leite do PAA, cestas básicas.",
    )
    endereco_sede = models.CharField(
        "Onde Fica Localizada (Endereço / Sede)",
        max_length=220,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Endereço institucional da sede ou referência de localização (sem dados residenciais privados — LGPD).",
    )
    bairro_base = models.CharField(
        "Bairro / Distrito da Sede",
        max_length=100,
        blank=True,
        help_text="Bairro ou distrito principal onde a instituição está situada em Feira de Santana.",
    )
    atende_na_sede = models.BooleanField(
        "Distribui na Própria Sede",
        default=False,
        help_text="Marque quando as refeições ou alimentos são entregues diretamente na sede da instituição.",
    )
    locais_distribuicao_resumo = models.TextField(
        "Onde Distribui as Refeições / Alimentos",
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Bairros, comunidades, unidades de saúde atendidas ou indicação de atendimento na sede.",
    )
    frequencia_atuacao = models.CharField(
        "Dias da Semana / Frequência de Oferta",
        max_length=180,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: Terças, quintas e sextas · ou: Conforme disponibilidade de insumos e doações.",
    )
    quantidade_ofertada = models.CharField(
        "Quantidade de Alimento Ofertado",
        max_length=120,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: 200 refeições, 116 refeições, ou conforme arrecadação.",
    )
    canal_publico = models.CharField(
        "Canal Público / Rede Social",
        max_length=150,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: @instagram ou site institucional público (opcional).",
    )
    email_institucional = models.EmailField(
        "E-mail Institucional Público",
        blank=True,
        help_text="Opcional. Informe apenas e-mail institucional autorizado.",
    )
    pendente_confirmacao = models.BooleanField(
        "Pendente de Confirmação Cadastral",
        default=False,
        help_text="Sinaliza à equipe administrativa que dados manuscritos/parciais aguardam confirmação com a instituição.",
    )
    observacoes_internas = models.TextField(
        "Observações Cadastrais Internas",
        blank=True,
        help_text="Visível apenas no Painel Gestor e Django Admin (ex.: notas de transcrição e conferência).",
    )
    ativa = models.BooleanField("Ativa", default=True)
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        verbose_name = "Entidade"
        verbose_name_plural = "Entidades"
        ordering = ["nome"]

    def __str__(self) -> str:
        if self.sigla:
            return f"{self.nome} ({self.sigla})"
        return self.nome

    def clean(self):
        super().clean()
        validar_sem_cpf_lgpd(self.nome)
        validar_sem_cpf_lgpd(self.sigla)
        validar_sem_cpf_lgpd(self.descricao)
        validar_sem_cpf_lgpd(self.itens_fornecidos)
        validar_sem_cpf_lgpd(self.endereco_sede)
        validar_sem_cpf_lgpd(self.locais_distribuicao_resumo)
        validar_sem_cpf_lgpd(self.frequencia_atuacao)
        validar_sem_cpf_lgpd(self.quantidade_ofertada)
        validar_sem_cpf_lgpd(self.canal_publico)

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = gerar_slug_unico(Entidade, self.nome, pk_atual=self.pk)
        super().save(*args, **kwargs)


class LocalAtuacao(models.Model):
    class TipoLocal(models.TextChoices):
        UPA = "UPA", "UPA (Unidade de Pronto Atendimento)"
        HOSPITAL = "HOSPITAL", "Hospital Público / Policlínica / UNACON"
        SEDE = "SEDE", "Sede de Entidade / Cozinha Comunitária"
        COMUNIDADE = "COMUNIDADE", "Bairro / Comunidade Vulnerável"
        CONDOMINIO = "CONDOMINIO", "Condomínio / Residencial MCMV"
        ZONA_RURAL = "ZONA_RURAL", "Povoado / Comunidade Rural"
        PRACA = "PRACA", "Praça / Espaço Público"
        TERMINAL = "TERMINAL", "Rodoviária / Terminal de Transbordo"
        VIADUTO = "VIADUTO", "Viaduto / Via Pública"
        PONTO_APOIO = "PONTO_APOIO", "Ponto de Apoio / Abrigo"
        OUTRO = "OUTRO", "Outro Local"

    class Regiao(models.TextChoices):
        CENTRO = "CENTRO", "Centro"
        NORTE = "NORTE", "Zona Norte"
        SUL = "SUL", "Zona Sul"
        LESTE = "LESTE", "Zona Leste"
        OESTE = "OESTE", "Zona Oeste"
        DISTRITO = "DISTRITO", "Distrito / Zona Rural"

    class Concentracao(models.TextChoices):
        BAIXA = "BAIXA", "Baixa (até 20 pessoas)"
        MEDIA = "MEDIA", "Média (20 a 50 pessoas)"
        ALTA = "ALTA", "Alta (50 a 100 pessoas)"
        CRITICA = "CRITICA", "Crítica (+100 pessoas)"

    nome = models.CharField(
        "Nome do Local",
        max_length=160,
        unique=True,
        validators=[validar_sem_cpf_lgpd],
    )
    slug = models.SlugField("Slug", max_length=180, unique=True, blank=True)
    tipo = models.CharField(
        "Categoria do Local",
        max_length=20,
        choices=TipoLocal.choices,
        default=TipoLocal.PRACA,
    )
    bairro = models.CharField("Bairro", max_length=100)
    regiao = models.CharField(
        "Região de Feira de Santana",
        max_length=15,
        choices=Regiao.choices,
        default=Regiao.CENTRO,
    )
    endereco_referencia = models.CharField(
        "Referência Pública de Localização",
        max_length=220,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: Próximo à recepção externa / Praça em frente.",
    )
    latitude = models.DecimalField(
        "Latitude",
        max_digits=9,
        decimal_places=6,
        validators=[
            MinValueValidator(Decimal("-90.0")),
            MaxValueValidator(Decimal("90.0")),
        ],
    )
    longitude = models.DecimalField(
        "Longitude",
        max_digits=9,
        decimal_places=6,
        validators=[
            MinValueValidator(Decimal("-180.0")),
            MaxValueValidator(Decimal("180.0")),
        ],
    )
    concentracao_estimada = models.CharField(
        "Concentração Estimada de Pessoas",
        max_length=15,
        choices=Concentracao.choices,
        default=Concentracao.MEDIA,
    )
    necessita_assistencia_urgente = models.BooleanField(
        "Sinalizar Necessidade de Assistência",
        default=False,
        help_text=(
            "Destaca este ponto no mapa como região desassistida ou com demanda "
            "reprimida precisando de novas entidades/turnos."
        ),
    )
    turnos_desassistidos = models.CharField(
        "Turnos / Dias que Precisam de Cobertura",
        max_length=180,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: Segundas, quintas e domingos à noite.",
    )
    observacoes_publicas = models.TextField(
        "Observações Públicas",
        blank=True,
        validators=[validar_sem_cpf_lgpd],
    )
    ativo = models.BooleanField("Ativo", default=True)
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        verbose_name = "Local de Atuação"
        verbose_name_plural = "Locais de Atuação"
        ordering = ["nome"]

    def __str__(self) -> str:
        return f"{self.nome} — {self.bairro}"

    def clean(self):
        super().clean()
        validar_sem_cpf_lgpd(self.nome)
        validar_sem_cpf_lgpd(self.bairro)
        validar_sem_cpf_lgpd(self.endereco_referencia)
        validar_sem_cpf_lgpd(self.turnos_desassistidos)
        validar_sem_cpf_lgpd(self.observacoes_publicas)

    @property
    def eh_unidade_saude(self) -> bool:
        return self.tipo in {self.TipoLocal.UPA, self.TipoLocal.HOSPITAL}

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = gerar_slug_unico(LocalAtuacao, self.nome, pk_atual=self.pk)
        super().save(*args, **kwargs)


class AgendaAcao(models.Model):
    class Frequencia(models.TextChoices):
        SEMANAL = "SEMANAL", "Recorrente Semanal"
        PONTUAL = "PONTUAL", "Ação Pontual (Data Específica)"

    class DiaSemana(models.IntegerChoices):
        SEGUNDA = 0, "Segunda-feira"
        TERCA = 1, "Terça-feira"
        QUARTA = 2, "Quarta-feira"
        QUINTA = 3, "Quinta-feira"
        SEXTA = 4, "Sexta-feira"
        SABADO = 5, "Sábado"
        DOMINGO = 6, "Domingo"

    class Turno(models.TextChoices):
        MANHA = "MANHA", "Manhã (05h às 11h59)"
        TARDE = "TARDE", "Tarde (12h às 17h59)"
        NOITE = "NOITE", "Noite (18h às 22h59)"
        MADRUGADA = "MADRUGADA", "Madrugada (23h às 04h59)"

    class TipoAlimentacao(models.TextChoices):
        MARMITA = "MARMITA", "Quentinha / Marmita / Refeição"
        SOPAO = "SOPAO", "Sopão"
        MINGAU = "MINGAU", "Mingau"
        SOPAO_MINGAU = "SOPAO_MINGAU", "Sopão e Mingau"
        CAFE_LANCHE = "CAFE_LANCHE", "Café, Pão, Cuscuz, Lanches e Frutas"
        CESTA_ALIMENTOS = "CESTA_ALIMENTOS", "Cesta Básica / Kit de Alimentos"
        LEITE_CESTA = "LEITE_CESTA", "Leite (PAA) e Complementos"
        PRODUCAO_REGIONAL = "PRODUCAO_REGIONAL", "Panificação / Comidas Tradicionais"
        OUTRO = "OUTRO", "Outro"

    entidade = models.ForeignKey(
        Entidade,
        on_delete=models.CASCADE,
        related_name="agendas",
        verbose_name="Entidade Responsável",
    )
    local = models.ForeignKey(
        LocalAtuacao,
        on_delete=models.CASCADE,
        related_name="agendas",
        verbose_name="Local de Atuação",
    )
    frequencia = models.CharField(
        "Frequência",
        max_length=15,
        choices=Frequencia.choices,
        default=Frequencia.SEMANAL,
    )
    dia_semana = models.IntegerField(
        "Dia da Semana",
        choices=DiaSemana.choices,
        null=True,
        blank=True,
    )
    data_especifica = models.DateField(
        "Data Específica",
        null=True,
        blank=True,
    )
    turno = models.CharField(
        "Turno de Atuação",
        max_length=15,
        choices=Turno.choices,
        default=Turno.NOITE,
    )
    horario_inicio = models.TimeField("Horário de Início")
    horario_fim = models.TimeField("Horário de Término", null=True, blank=True)
    tipo_alimentacao = models.CharField(
        "Tipo de Alimentação",
        max_length=20,
        choices=TipoAlimentacao.choices,
        default=TipoAlimentacao.SOPAO,
    )
    itens_detalhe = models.CharField(
        "Detalhamento (Opcional)",
        max_length=200,
        blank=True,
        validators=[validar_sem_cpf_lgpd],
        help_text="Ex.: Sopa de carne com legumes e pão.",
    )
    refeicoes_estimadas = models.PositiveIntegerField(
        "Estimativa de Porções",
        default=50,
        validators=[MinValueValidator(1)],
    )
    ativa = models.BooleanField("Agenda Ativa", default=True)
    criado_em = models.DateTimeField("Criado em", auto_now_add=True)
    atualizado_em = models.DateTimeField("Atualizado em", auto_now=True)

    class Meta:
        verbose_name = "Agenda de Ação"
        verbose_name_plural = "Agendas de Ações"
        ordering = ["dia_semana", "horario_inicio", "local__nome"]
        indexes = [
            models.Index(fields=["local", "turno", "ativa"]),
            models.Index(fields=["frequencia", "dia_semana", "ativa"]),
            models.Index(fields=["data_especifica", "ativa"]),
        ]

    def __str__(self) -> str:
        quando = self.resumo_quando
        return f"{self.entidade.nome} → {self.local.nome} ({quando} · {self.get_turno_display()})"

    @property
    def resumo_quando(self) -> str:
        if self.frequencia == self.Frequencia.PONTUAL and self.data_especifica:
            dia_txt = self.get_dia_semana_display() or ""
            return f"{self.data_especifica.strftime('%d/%m/%Y')} ({dia_txt})"
        return f"Toda {self.get_dia_semana_display()}"

    @property
    def resumo_horario(self) -> str:
        inicio = self.horario_inicio.strftime("%Hh%M") if self.horario_inicio else ""
        if self.horario_fim:
            return f"{inicio} às {self.horario_fim.strftime('%Hh%M')}"
        return inicio

    def clean(self):
        super().clean()
        if self.frequencia == self.Frequencia.SEMANAL:
            if self.dia_semana is None:
                raise ValidationError(
                    {
                        "dia_semana": "Selecione o dia da semana para agendas recorrentes."
                    }
                )
            self.data_especifica = None
        elif self.frequencia == self.Frequencia.PONTUAL:
            if not self.data_especifica:
                raise ValidationError(
                    {"data_especifica": "Informe a data específica da ação pontual."}
                )
            self.dia_semana = self.data_especifica.weekday()

        if self.horario_inicio and self.horario_fim:
            if self.horario_fim == self.horario_inicio:
                raise ValidationError(
                    {
                        "horario_fim": "O horário de término deve ser diferente do horário de início."
                    }
                )

    def save(self, *args, **kwargs):
        if self.frequencia == self.Frequencia.PONTUAL and self.data_especifica:
            self.dia_semana = self.data_especifica.weekday()
        elif self.frequencia == self.Frequencia.SEMANAL:
            self.data_especifica = None
        super().save(*args, **kwargs)
