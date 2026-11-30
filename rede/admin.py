"""Configuração customizada do Django Admin em português com alertas de sobreposição."""

from django.contrib import admin, messages

from rede.models import AgendaAcao, Entidade, LocalAtuacao
from rede.services import verificar_sobreposicao_candidata


@admin.register(Entidade)
class EntidadeAdmin(admin.ModelAdmin):
    list_display = (
        "nome",
        "sigla",
        "natureza",
        "eh_voluntaria",
        "itens_fornecidos",
        "bairro_base",
        "ativa",
    )
    list_filter = ("ativa", "eh_voluntaria", "natureza")
    search_fields = ("nome", "sigla", "itens_fornecidos", "bairro_base")
    prepopulated_fields = {"slug": ("nome",)}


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
