"""
Motor de regras de negócio da Conexão Comunitária:
- Detecção híbrida de sobreposição de turnos (Semanal × Semanal, Pontual × Semanal,
  Semanal × Pontual futura, Pontual × Pontual na mesma data) SEM bloqueio (alerta solidário).
- Suporte irrestrito à mesma entidade atuando em múltiplos locais no mesmo turno.
- Classificação territorial de cobertura (Assistido, Alerta de Sobreposição,
  Cobertura Parcial / Alta Demanda, Região Desassistida).
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable

from django.db.models import Q, QuerySet
from django.utils import timezone

from rede.models import AgendaAcao, Entidade, LocalAtuacao


class StatusCobertura:
    ASSISTIDO = "ASSISTIDO"
    SOBREPOSTO = "SOBREPOSTO"
    PARCIAL_PRIORITARIO = "PARCIAL_PRIORITARIO"
    DESASSISTIDO = "DESASSISTIDO"


META_STATUS_COBERTURA = {
    StatusCobertura.ASSISTIDO: {
        "codigo": StatusCobertura.ASSISTIDO,
        "rotulo": "Local Assistido",
        "descricao": "Atendimento regular organizado sem sobreposição de turno.",
        "cor_hex": "#059669",
        "badge_css": "bg-emerald-100 text-emerald-800 border-emerald-200",
    },
    StatusCobertura.SOBREPOSTO: {
        "codigo": StatusCobertura.SOBREPOSTO,
        "rotulo": "Alerta de Sobreposição",
        "descricao": "Mais de uma entidade agendada no mesmo turno e dia.",
        "cor_hex": "#d97706",
        "badge_css": "bg-amber-100 text-amber-900 border-amber-300",
    },
    StatusCobertura.PARCIAL_PRIORITARIO: {
        "codigo": StatusCobertura.PARCIAL_PRIORITARIO,
        "rotulo": "Demanda Alta / Parcial",
        "descricao": "Possui alguma ação, mas ainda há dias/turnos precisando de apoio.",
        "cor_hex": "#ea580c",
        "badge_css": "bg-orange-100 text-orange-900 border-orange-300",
    },
    StatusCobertura.DESASSISTIDO: {
        "codigo": StatusCobertura.DESASSISTIDO,
        "rotulo": "Precisa de Assistência",
        "descricao": "Local mapeado sem nenhuma ação vigente no momento.",
        "cor_hex": "#e11d48",
        "badge_css": "bg-rose-100 text-rose-900 border-rose-300",
    },
}


@dataclass
class ResultadoSobreposicao:
    local: LocalAtuacao
    conflitos_outras_entidades: list[AgendaAcao] = field(default_factory=list)
    duplicidades_mesma_entidade: list[AgendaAcao] = field(default_factory=list)
    locais_alternativos_sugeridos: list[LocalAtuacao] = field(default_factory=list)

    @property
    def possui_alerta_outra_entidade(self) -> bool:
        return len(self.conflitos_outras_entidades) > 0

    @property
    def possui_qualquer_alerta(self) -> bool:
        return bool(self.conflitos_outras_entidades or self.duplicidades_mesma_entidade)


@dataclass
class AlertaSobreposicaoAtivo:
    local: LocalAtuacao
    turno: str
    turno_display: str
    referencia_temporal: str
    agendas: list[AgendaAcao]
    entidades_nomes: list[str]


def data_hoje_local(hoje: date | None = None) -> date:
    return hoje or timezone.localdate()


def buscar_agendas_vigentes(hoje: date | None = None) -> QuerySet[AgendaAcao]:
    """Retorna agendas ativas (semanais ou pontuais hoje/futuras) de entidades e locais ativos."""
    ref = data_hoje_local(hoje)
    return (
        AgendaAcao.objects.filter(
            ativa=True,
            entidade__ativa=True,
            local__ativo=True,
        )
        .filter(
            Q(frequencia=AgendaAcao.Frequencia.SEMANAL)
            | Q(
                frequencia=AgendaAcao.Frequencia.PONTUAL,
                data_especifica__gte=ref,
            )
        )
        .select_related("entidade", "local")
    )


def sugerir_locais_desassistidos(
    *,
    turno: str | None = None,
    dia_semana: int | None = None,
    excluir_local_ids: Iterable[int] = (),
    hoje: date | None = None,
    limite: int = 4,
) -> list[LocalAtuacao]:
    """
    Sugere locais ativos que estão sem assistência ou sinalizados como prioritários
    e livres no turno/dia informado, auxiliando a redistribuição voluntária.
    """
    ref = data_hoje_local(hoje)
    agendas_qs = buscar_agendas_vigentes(hoje=ref)
    if turno:
        agendas_qs = agendas_qs.filter(turno=turno)
    if dia_semana is not None:
        agendas_qs = agendas_qs.filter(dia_semana=dia_semana)

    locais_ja_ocupados_ids = set(agendas_qs.values_list("local_id", flat=True))
    excluir_ids = set(excluir_local_ids) | locais_ja_ocupados_ids

    candidatos = list(
        LocalAtuacao.objects.filter(ativo=True)
        .exclude(id__in=excluir_ids)
        .order_by("-necessita_assistencia_urgente", "nome")[:limite]
    )
    return candidatos


def verificar_sobreposicao_candidata(
    *,
    entidade: Entidade | None,
    local: LocalAtuacao,
    frequencia: str,
    turno: str,
    dia_semana: int | None = None,
    data_especifica: date | None = None,
    ignorar_agenda_id: int | None = None,
    hoje: date | None = None,
) -> ResultadoSobreposicao:
    """
    Verifica se já existe trabalho agendado no mesmo local, turno e janela de dia/data.
    NÃO bloqueia o salvamento: retorna os dados estruturados para alerta solidário.
    """
    ref = data_hoje_local(hoje)
    dia_efetivo = (
        data_especifica.weekday()
        if frequencia == AgendaAcao.Frequencia.PONTUAL and data_especifica
        else dia_semana
    )

    qs = AgendaAcao.objects.filter(
        ativa=True,
        entidade__ativa=True,
        local=local,
        turno=turno,
    ).select_related("entidade", "local")

    if ignorar_agenda_id:
        qs = qs.exclude(pk=ignorar_agenda_id)

    if frequencia == AgendaAcao.Frequencia.SEMANAL and dia_efetivo is not None:
        qs = qs.filter(
            Q(frequencia=AgendaAcao.Frequencia.SEMANAL, dia_semana=dia_efetivo)
            | Q(
                frequencia=AgendaAcao.Frequencia.PONTUAL,
                data_especifica__gte=ref,
                dia_semana=dia_efetivo,
            )
        )
    elif frequencia == AgendaAcao.Frequencia.PONTUAL and data_especifica is not None:
        qs = qs.filter(
            Q(frequencia=AgendaAcao.Frequencia.SEMANAL, dia_semana=dia_efetivo)
            | Q(
                frequencia=AgendaAcao.Frequencia.PONTUAL,
                data_especifica=data_especifica,
            )
        )
    else:
        return ResultadoSobreposicao(local=local)

    conflitos_outras = []
    duplicidades_mesma = []
    entidade_id = entidade.pk if entidade else None

    for agenda in qs.order_by("horario_inicio", "entidade__nome"):
        if entidade_id and agenda.entidade_id == entidade_id:
            duplicidades_mesma.append(agenda)
        else:
            conflitos_outras.append(agenda)

    sugestoes = []
    if conflitos_outras:
        sugestoes = sugerir_locais_desassistidos(
            turno=turno,
            dia_semana=dia_efetivo,
            excluir_local_ids=[local.pk],
            hoje=ref,
        )

    return ResultadoSobreposicao(
        local=local,
        conflitos_outras_entidades=conflitos_outras,
        duplicidades_mesma_entidade=duplicidades_mesma,
        locais_alternativos_sugeridos=sugestoes,
    )


def mapear_sobreposicoes_vigentes(
    agendas_vigentes: Iterable[AgendaAcao] | None = None,
    hoje: date | None = None,
) -> tuple[list[AlertaSobreposicaoAtivo], set[int], set[int]]:
    """
    Analisa todas as agendas vigentes e retorna:
    1. Lista de AlertaSobreposicaoAtivo (slots com 2+ entidades distintas no mesmo local e turno)
    2. Conjunto de IDs de AgendaAcao envolvidas em sobreposição entre entidades
    3. Conjunto de IDs de LocalAtuacao com sobreposição ativa
    """
    if agendas_vigentes is None:
        agendas = list(buscar_agendas_vigentes(hoje=hoje))
    else:
        agendas = list(agendas_vigentes)

    semanais_por_slot: dict[tuple[int, str, int], list[AgendaAcao]] = defaultdict(list)
    pontuais_por_data: dict[tuple[int, str, date], list[AgendaAcao]] = defaultdict(list)

    for ag in agendas:
        if ag.frequencia == AgendaAcao.Frequencia.SEMANAL and ag.dia_semana is not None:
            semanais_por_slot[(ag.local_id, ag.turno, ag.dia_semana)].append(ag)
        elif ag.frequencia == AgendaAcao.Frequencia.PONTUAL and ag.data_especifica:
            pontuais_por_data[(ag.local_id, ag.turno, ag.data_especifica)].append(ag)

    alertas: list[AlertaSobreposicaoAtivo] = []
    agendas_sobrepostas_ids: set[int] = set()
    locais_sobrepostos_ids: set[int] = set()
    chaves_registradas: set[tuple] = set()

    # 1. Slots semanais com 2+ entidades distintas
    for (local_id, turno, dia_semana), lista_semanal in semanais_por_slot.items():
        entidades_distintas = {a.entidade_id for a in lista_semanal}
        if len(entidades_distintas) >= 2:
            chave = ("SEMANAL", local_id, turno, dia_semana)
            chaves_registradas.add(chave)
            exemplo = lista_semanal[0]
            nomes = sorted({a.entidade.nome for a in lista_semanal})
            alertas.append(
                AlertaSobreposicaoAtivo(
                    local=exemplo.local,
                    turno=turno,
                    turno_display=exemplo.get_turno_display(),
                    referencia_temporal=f"Toda {exemplo.get_dia_semana_display()}",
                    agendas=sorted(lista_semanal, key=lambda x: x.horario_inicio),
                    entidades_nomes=nomes,
                )
            )
            locais_sobrepostos_ids.add(local_id)
            agendas_sobrepostas_ids.update(a.id for a in lista_semanal)

    # 2. Slots de datas pontuais combinados com semanais do mesmo dia da semana
    for (local_id, turno, data_esp), lista_pontual in pontuais_por_data.items():
        semanais_mesmo_dia = semanais_por_slot.get(
            (local_id, turno, data_esp.weekday()), []
        )
        combinadas = lista_pontual + semanais_mesmo_dia
        entidades_distintas = {a.entidade_id for a in combinadas}
        if len(entidades_distintas) >= 2:
            exemplo = lista_pontual[0]
            nomes = sorted({a.entidade.nome for a in combinadas})
            dia_label = exemplo.get_dia_semana_display()
            alertas.append(
                AlertaSobreposicaoAtivo(
                    local=exemplo.local,
                    turno=turno,
                    turno_display=exemplo.get_turno_display(),
                    referencia_temporal=f"{data_esp.strftime('%d/%m/%Y')} ({dia_label})",
                    agendas=sorted(combinadas, key=lambda x: x.horario_inicio),
                    entidades_nomes=nomes,
                )
            )
            locais_sobrepostos_ids.add(local_id)
            agendas_sobrepostas_ids.update(a.id for a in combinadas)

    alertas.sort(key=lambda al: (al.local.nome, al.turno))
    return alertas, agendas_sobrepostas_ids, locais_sobrepostos_ids


def classificar_cobertura_local(
    local: LocalAtuacao,
    agendas_do_local: list[AgendaAcao],
    possui_sobreposicao: bool,
) -> dict:
    """Retorna os metadados de cobertura territorial de um LocalAtuacao."""
    if not agendas_do_local:
        return META_STATUS_COBERTURA[StatusCobertura.DESASSISTIDO]
    if possui_sobreposicao:
        return META_STATUS_COBERTURA[StatusCobertura.SOBREPOSTO]
    if local.necessita_assistencia_urgente:
        return META_STATUS_COBERTURA[StatusCobertura.PARCIAL_PRIORITARIO]
    return META_STATUS_COBERTURA[StatusCobertura.ASSISTIDO]


def construir_panorama_territorial(hoje: date | None = None) -> dict:
    """
    Consolida locais ativos, agendas vigentes, status de cobertura e alertas de sobreposição
    em poucas queries otimizadas para o mapa público, páginas e painel administrativo.
    """
    ref = data_hoje_local(hoje)
    locais = list(LocalAtuacao.objects.filter(ativo=True).order_by("nome"))
    agendas = list(buscar_agendas_vigentes(hoje=ref))
    alertas, agendas_sobrepostas_ids, locais_sobrepostos_ids = (
        mapear_sobreposicoes_vigentes(agendas, hoje=ref)
    )

    agendas_por_local: dict[int, list[AgendaAcao]] = defaultdict(list)
    for ag in agendas:
        ag.em_sobreposicao = ag.id in agendas_sobrepostas_ids
        agendas_por_local[ag.local_id].append(ag)

    locais_enriquecidos = []
    contagem_status = {
        StatusCobertura.ASSISTIDO: 0,
        StatusCobertura.SOBREPOSTO: 0,
        StatusCobertura.PARCIAL_PRIORITARIO: 0,
        StatusCobertura.DESASSISTIDO: 0,
    }

    for loc in locais:
        ags_loc = agendas_por_local.get(loc.id, [])
        tem_sobreposicao = loc.id in locais_sobrepostos_ids
        meta = classificar_cobertura_local(loc, ags_loc, tem_sobreposicao)
        loc.agendas_vigentes_lista = ags_loc
        loc.status_meta = meta
        loc.total_acoes_vigentes = len(ags_loc)
        loc.entidades_atuantes = sorted({a.entidade.nome for a in ags_loc})
        contagem_status[meta["codigo"]] += 1
        locais_enriquecidos.append(loc)

    precisam_apoio = [
        loc
        for loc in locais_enriquecidos
        if loc.status_meta["codigo"]
        in {StatusCobertura.DESASSISTIDO, StatusCobertura.PARCIAL_PRIORITARIO}
    ]

    return {
        "locais": locais_enriquecidos,
        "agendas": agendas,
        "alertas_sobreposicao": alertas,
        "agendas_sobrepostas_ids": agendas_sobrepostas_ids,
        "locais_sobrepostos_ids": locais_sobrepostos_ids,
        "contagem_status": contagem_status,
        "locais_precisando_apoio": precisam_apoio,
    }
