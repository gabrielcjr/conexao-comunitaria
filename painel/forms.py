"""Formulários administrativos com suporte a múltiplos locais por turno e proteção LGPD."""

from django import forms
from django.core.exceptions import ValidationError
from django.db.models import Q

from rede.models import AgendaAcao, Entidade, LocalAtuacao, validar_sem_cpf_lgpd

INPUT_CSS = (
    "w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2.5 text-sm "
    "text-stone-900 shadow-xs placeholder:text-stone-400 focus:border-amber-600 "
    "focus:outline-none focus:ring-2 focus:ring-amber-500/20"
)
CHECKBOX_CSS = "h-4 w-4 rounded border-stone-300 text-amber-600 focus:ring-amber-500"


class EstilizadoFormMixin:
    """Aplica classes Tailwind padronizadas aos campos do formulário."""

    def _estilizar_campos(self):
        for nome, campo in self.fields.items():
            widget = campo.widget
            if isinstance(widget, forms.CheckboxSelectMultiple):
                continue
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", CHECKBOX_CSS)
            else:
                widget.attrs.setdefault("class", INPUT_CSS)


class EntidadeForm(EstilizadoFormMixin, forms.ModelForm):
    class Meta:
        model = Entidade
        fields = [
            "nome",
            "sigla",
            "natureza",
            "eh_voluntaria",
            "endereco_sede",
            "bairro_base",
            "atende_na_sede",
            "itens_fornecidos",
            "quantidade_ofertada",
            "frequencia_atuacao",
            "locais_distribuicao_resumo",
            "descricao",
            "canal_publico",
            "email_institucional",
            "pendente_confirmacao",
            "observacoes_internas",
            "ativa",
        ]
        widgets = {
            "endereco_sede": forms.TextInput(
                attrs={"placeholder": "Ex.: Rua da Concórdia, nº 265-C — Queimadinha"}
            ),
            "bairro_base": forms.TextInput(
                attrs={"placeholder": "Ex.: Queimadinha, George Américo, Tiquaruçu"}
            ),
            "itens_fornecidos": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Quentinhas, sopa, mingau, leite do PAA, cestas básicas"
                }
            ),
            "quantidade_ofertada": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: 200 refeições, 116 refeições ou conforme arrecadação"
                }
            ),
            "frequencia_atuacao": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Terça, quarta e quinta · ou: Quando há insumos"
                }
            ),
            "locais_distribuicao_resumo": forms.Textarea(
                attrs={
                    "rows": 2,
                    "placeholder": "Ex.: Na sede; ou: Conceição, Aeroporto e Alto do Rosário",
                }
            ),
            "descricao": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Resumo institucional das ações solidárias (sem dados pessoais sensíveis — LGPD).",
                }
            ),
            "canal_publico": forms.TextInput(
                attrs={"placeholder": "Ex.: @instagram ou site institucional"}
            ),
            "observacoes_internas": forms.Textarea(
                attrs={
                    "rows": 2,
                    "placeholder": "Anotações internas da equipe administrativa (ex.: confirmar número do imóvel).",
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._estilizar_campos()


class LocalAtuacaoForm(EstilizadoFormMixin, forms.ModelForm):
    class Meta:
        model = LocalAtuacao
        fields = [
            "nome",
            "tipo",
            "bairro",
            "regiao",
            "endereco_referencia",
            "latitude",
            "longitude",
            "concentracao_estimada",
            "necessita_assistencia_urgente",
            "turnos_desassistidos",
            "observacoes_publicas",
            "ativo",
        ]
        widgets = {
            "latitude": forms.NumberInput(
                attrs={"step": "0.000001", "id": "id_latitude"}
            ),
            "longitude": forms.NumberInput(
                attrs={"step": "0.000001", "id": "id_longitude"}
            ),
            "observacoes_publicas": forms.Textarea(
                attrs={
                    "rows": 3,
                    "placeholder": "Informações úteis para equipes (ex.: ponto exato de entrega, perfil de demanda).",
                }
            ),
            "turnos_desassistidos": forms.TextInput(
                attrs={
                    "placeholder": "Ex.: Faltam equipes nas segundas e quintas à noite"
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._estilizar_campos()


class AgendaMultiLocalCreateForm(EstilizadoFormMixin, forms.Form):
    """
    Permite agendar uma entidade em UM ou MÚLTIPLOS locais num mesmo turno
    (ex.: rota do sopão e mingau passando por UPA e Hospital na mesma noite).
    """

    entidade = forms.ModelChoiceField(
        label="Entidade Responsável",
        queryset=Entidade.objects.filter(ativa=True).order_by("nome"),
    )
    locais = forms.ModelMultipleChoiceField(
        label="Local(is) Atendido(s) neste Turno",
        queryset=LocalAtuacao.objects.filter(ativo=True).order_by("nome"),
        widget=forms.CheckboxSelectMultiple,
        help_text="Você pode marcar mais de um local caso a mesma entidade atenda múltiplos pontos no mesmo turno.",
    )
    frequencia = forms.ChoiceField(
        label="Frequência",
        choices=AgendaAcao.Frequencia.choices,
        initial=AgendaAcao.Frequencia.SEMANAL,
    )
    dia_semana = forms.TypedChoiceField(
        label="Dia da Semana (para Recorrente Semanal)",
        choices=[("", "Selecione o dia...")] + list(AgendaAcao.DiaSemana.choices),
        coerce=int,
        empty_value=None,
        required=False,
    )
    data_especifica = forms.DateField(
        label="Data Específica (para Ação Pontual)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    turno = forms.ChoiceField(
        label="Turno",
        choices=AgendaAcao.Turno.choices,
        initial=AgendaAcao.Turno.NOITE,
    )
    horario_inicio = forms.TimeField(
        label="Horário de Início",
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        initial="19:30",
    )
    horario_fim = forms.TimeField(
        label="Horário de Término (Opcional)",
        required=False,
        widget=forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
    )
    tipo_alimentacao = forms.ChoiceField(
        label="Tipo de Alimentação",
        choices=AgendaAcao.TipoAlimentacao.choices,
        initial=AgendaAcao.TipoAlimentacao.SOPAO_MINGAU,
    )
    itens_detalhe = forms.CharField(
        label="Detalhamento (Opcional)",
        max_length=200,
        required=False,
        validators=[validar_sem_cpf_lgpd],
        widget=forms.TextInput(
            attrs={"placeholder": "Ex.: Sopão de legumes, mingau de milho e pão"}
        ),
    )
    refeicoes_estimadas = forms.IntegerField(
        label="Estimativa de Porções por Local",
        min_value=1,
        initial=60,
    )
    ativa = forms.BooleanField(
        label="Agenda Ativa",
        required=False,
        initial=True,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["entidade"].queryset = Entidade.objects.filter(ativa=True).order_by(
            "nome"
        )
        self.fields["locais"].queryset = LocalAtuacao.objects.filter(
            ativo=True
        ).order_by("nome")
        self._estilizar_campos()

    def clean(self):
        cleaned = super().clean()
        frequencia = cleaned.get("frequencia")
        dia_semana = cleaned.get("dia_semana")
        data_especifica = cleaned.get("data_especifica")
        horario_inicio = cleaned.get("horario_inicio")
        horario_fim = cleaned.get("horario_fim")

        if frequencia == AgendaAcao.Frequencia.SEMANAL:
            if dia_semana is None:
                self.add_error(
                    "dia_semana",
                    "Selecione o dia da semana para agendas recorrentes.",
                )
            cleaned["data_especifica"] = None
        elif frequencia == AgendaAcao.Frequencia.PONTUAL:
            if not data_especifica:
                self.add_error(
                    "data_especifica",
                    "Informe a data específica para ações pontuais.",
                )
            else:
                cleaned["dia_semana"] = data_especifica.weekday()

        if horario_inicio and horario_fim and horario_inicio == horario_fim:
            self.add_error(
                "horario_fim",
                "O horário de término deve ser diferente do horário de início.",
            )

        locais = cleaned.get("locais")
        if not locais:
            raise ValidationError("Selecione ao menos um local de atuação.")

        return cleaned


class AgendaEdicaoForm(EstilizadoFormMixin, forms.ModelForm):
    class Meta:
        model = AgendaAcao
        fields = [
            "entidade",
            "local",
            "frequencia",
            "dia_semana",
            "data_especifica",
            "turno",
            "horario_inicio",
            "horario_fim",
            "tipo_alimentacao",
            "itens_detalhe",
            "refeicoes_estimadas",
            "ativa",
        ]
        widgets = {
            "data_especifica": forms.DateInput(
                attrs={"type": "date"}, format="%Y-%m-%d"
            ),
            "horario_inicio": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "horario_fim": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        ent_pk = (
            self.instance.entidade_id if self.instance and self.instance.pk else None
        )
        loc_pk = self.instance.local_id if self.instance and self.instance.pk else None
        self.fields["entidade"].queryset = Entidade.objects.filter(
            Q(ativa=True) | Q(pk=ent_pk)
        ).order_by("nome")
        self.fields["local"].queryset = LocalAtuacao.objects.filter(
            Q(ativo=True) | Q(pk=loc_pk)
        ).order_by("nome")
        self._estilizar_campos()
