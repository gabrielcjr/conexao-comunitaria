"""Configuração customizada do Django Admin 100% em Português com alertas solidários."""

from django.contrib import admin, messages

from rede.models import AgendaAcao, Entidade, LocalAtuacao
from rede.services import verificar_sobreposicao_candidata


@admin.action(description="Ativar registros selecionados")
def acao_ativar_entidades(modeladmin, request, queryset):
    atualizados = queryset.update(ativa=True)
    modeladmin.message_user(
        request,
        f"{atualizados} entidade(s) ativada(s) com sucesso.",
        messages.SUCCESS,
    )


@admin.action(description="Desativar registros selecionados")
def acao_desativar_entidades(modeladmin, request, queryset):
    atualizados = queryset.update(ativa=False)
    modeladmin.message_user(
        request,
        f"{atualizados} entidade(s) desativada(s).",
        messages.INFO,
    )


@admin.register(Entidade)
class EntidadeAdmin(admin.ModelAdmin):
    list_display = (
        "nome",
        "sigla",
        "natureza",
        "bairro_base",
        "atende_na_sede",
        "quantidade_ofertada",
        "pendente_confirmacao",
        "ativa",
    )
    list_filter = (
        "ativa",
        "pendente_confirmacao",
        "atende_na_sede",
        "eh_voluntaria",
        "natureza",
    )
    search_fields = (
        "nome",
        "sigla",
        "endereco_sede",
        "bairro_base",
        "itens_fornecidos",
        "locais_distribuicao_resumo",
        "frequencia_atuacao",
    )
    prepopulated_fields = {"slug": ("nome",)}
    readonly_fields = ("criado_em", "atualizado_em")
    actions = [acao_ativar_entidades, acao_desativar_entidades]
    fieldsets = (
        (
            "Identificação Institucional",
            {
                "fields": (
                    "nome",
                    "sigla",
                    "slug",
                    "natureza",
                    "eh_voluntaria",
                )
            },
        ),
        (
            "Localização da Sede e Abrangência",
            {
                "fields": (
                    "endereco_sede",
                    "bairro_base",
                    "atende_na_sede",
                    "locais_distribuicao_resumo",
                )
            },
        ),
        (
            "Oferta de Alimentos, Frequência e Quantidade",
            {
                "fields": (
                    "itens_fornecidos",
                    "quantidade_ofertada",
                    "frequencia_atuacao",
                    "descricao",
                )
            },
        ),
        (
            "Canais Públicos Autorizados (LGPD)",
            {
                "description": (
                    "Informe apenas canais institucionais públicos. Não cadastre CPF, "
                    "endereço residencial ou telefone pessoal."
                ),
                "fields": ("canal_publico", "email_institucional"),
            },
        ),
        (
            "Conferência Cadastral (Uso Interno) e Datas",
            {
                "fields": (
                    "ativa",
                    "pendente_confirmacao",
                    "observacoes_internas",
                    "criado_em",
                    "atualizado_em",
                )
            },
        ),
    )


@admin.action(description="Sinalizar necessidade prioritária de assistência")
def acao_marcar_assistencia_urgente(modeladmin, request, queryset):
    atualizados = queryset.update(necessita_assistencia_urgente=True)
    modeladmin.message_user(
        request,
        f"{atualizados} local(is) sinalizado(s) com necessidade de assistência.",
        messages.SUCCESS,
    )


@admin.action(description="Remover sinalização de necessidade prioritária")
def acao_desmarcar_assistencia_urgente(modeladmin, request, queryset):
    atualizados = queryset.update(necessita_assistencia_urgente=False)
    modeladmin.message_user(
        request,
        f"Sinalização removida de {atualizados} local(is).",
        messages.INFO,
    )


@admin.register(LocalAtuacao)
class LocalAtuacaoAdmin(admin.ModelAdmin):
    list_display = (
        "nome",
        "tipo",
        "bairro",
        "regiao",
        "concentracao_estimada",
        "necessita_assistencia_urgente",
        "ativo",
    )
    list_filter = (
        "ativo",
        "necessita_assistencia_urgente",
        "tipo",
        "regiao",
        "concentracao_estimada",
    )
    search_fields = ("nome", "bairro", "endereco_referencia")
    prepopulated_fields = {"slug": ("nome",)}
    readonly_fields = ("criado_em", "atualizado_em")
    actions = [acao_marcar_assistencia_urgente, acao_desmarcar_assistencia_urgente]
    fieldsets = (
        (
            "Identificação do Ponto de Atuação",
            {"fields": ("nome", "slug", "tipo", "concentracao_estimada")},
        ),
        (
            "Localização Geográfica (Feira de Santana)",
            {
                "fields": (
                    "bairro",
                    "regiao",
                    "endereco_referencia",
                    ("latitude", "longitude"),
                )
            },
        ),
        (
            "Mapeamento de Lacunas e Demanda",
            {
                "fields": (
                    "necessita_assistencia_urgente",
                    "turnos_desassistidos",
                    "observacoes_publicas",
                )
            },
        ),
        (
            "Situação e Datas",
            {"fields": ("ativo", "criado_em", "atualizado_em")},
        ),
    )


@admin.register(AgendaAcao)
class AgendaAcaoAdmin(admin.ModelAdmin):
    list_display = (
        "entidade",
        "local",
        "frequencia",
        "dia_semana",
        "data_especifica",
        "turno",
        "horario_inicio",
        "tipo_alimentacao",
        "refeicoes_estimadas",
        "ativa",
    )
    list_filter = (
        "ativa",
        "frequencia",
        "turno",
        "dia_semana",
        "tipo_alimentacao",
        "local__tipo",
        "local__regiao",
    )
    search_fields = (
        "entidade__nome",
        "local__nome",
        "local__bairro",
        "itens_detalhe",
    )
    autocomplete_fields = ("entidade", "local")
    readonly_fields = ("criado_em", "atualizado_em")
    fieldsets = (
        (
            "Entidade e Local",
            {"fields": ("entidade", "local")},
        ),
        (
            "Recorrência, Dia e Turno",
            {
                "description": (
                    "Para ações recorrentes semanais, escolha o Dia da Semana. "
                    "Para ações pontuais, informe a Data Específica."
                ),
                "fields": ("frequencia", "dia_semana", "data_especifica", "turno"),
            },
        ),
        (
            "Horário e Alimentação",
            {
                "fields": (
                    ("horario_inicio", "horario_fim"),
                    "tipo_alimentacao",
                    "refeicoes_estimadas",
                    "itens_detalhe",
                )
            },
        ),
        (
            "Situação e Datas",
            {"fields": ("ativa", "criado_em", "atualizado_em")},
        ),
    )

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.ativa:
            verificacao = verificar_sobreposicao_candidata(
                entidade=obj.entidade,
                local=obj.local,
                frequencia=obj.frequencia,
                turno=obj.turno,
                dia_semana=obj.dia_semana,
                data_especifica=obj.data_especifica,
                ignorar_agenda_id=obj.pk,
            )
            if verificacao.possui_alerta_outra_entidade:
                nomes = ", ".join(
                    sorted(
                        {
                            ag.entidade.nome
                            for ag in verificacao.conflitos_outras_entidades
                        }
                    )
                )
                messages.warning(
                    request,
                    f"Atenção (Sobreposição Solidária): A agenda foi salva, porém já existe "
                    f"atuação cadastrada para {obj.local.nome} neste mesmo turno/dia por: "
                    f"{nomes}. Recomenda-se diálogo entre as equipes.",
                )
