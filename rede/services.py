"""
Motor de regras de negócio da Conexão Comunitária:
- Detecção híbrida de sobreposição de turnos (Semanal × Semanal, Pontual × Semanal,
  Semanal × Pontual futura, Pontual × Pontual na mesma data) SEM bloqueio (alerta solidário).
- Suporte irrestrito à mesma entidade atuando em múltiplos locais no mesmo turno.
- Classificação territorial de cobertura (Assistido, Alerta de Sobreposição,
  Cobertura Parcial / Alta Demanda, Região Desassistida).
"""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from typing import Iterable

from django.db.models import Max, Q, QuerySet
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
    data_especifica: date | None = None,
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
    if data_especifica is not None:
        agendas_qs = agendas_qs.filter(
            Q(
                frequencia=AgendaAcao.Frequencia.SEMANAL,
                dia_semana=data_especifica.weekday(),
            )
            | Q(
                frequencia=AgendaAcao.Frequencia.PONTUAL,
                data_especifica=data_especifica,
            )
        )
    elif dia_semana is not None:
        agendas_qs = agendas_qs.filter(dia_semana=dia_semana)

    locais_ja_ocupados_ids = set(agendas_qs.values_list("local_id", flat=True))
    excluir_ids = set(excluir_local_ids) | locais_ja_ocupados_ids

    candidatos = list(
        LocalAtuacao.objects.filter(ativo=True)
        .exclude(id__in=excluir_ids)
        .order_by("-necessita_assistencia_urgente", "nome")[:limite]
    )
    return candidatos


def agendas_colidem_na_janela(a: AgendaAcao, b: AgendaAcao) -> bool:
    """
    Verifica se duas ações colidem exatamente no mesmo local, turno e janela temporal.
    Duas ações PONTUAIS só colidem se ocorrerem na mesma `data_especifica`.
    """
    if a.local_id != b.local_id or a.turno != b.turno:
        return False

    if (
        a.frequencia == AgendaAcao.Frequencia.PONTUAL
        and b.frequencia == AgendaAcao.Frequencia.PONTUAL
    ):
        return bool(a.data_especifica and a.data_especifica == b.data_especifica)

    dia_a = (
        a.data_especifica.weekday()
        if a.frequencia == AgendaAcao.Frequencia.PONTUAL and a.data_especifica
        else a.dia_semana
    )
    dia_b = (
        b.data_especifica.weekday()
        if b.frequencia == AgendaAcao.Frequencia.PONTUAL and b.data_especifica
        else b.dia_semana
    )
    return dia_a is not None and dia_a == dia_b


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
            data_especifica=data_especifica,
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


NOMES_CURTOS_DIA = {
    0: "Seg",
    1: "Ter",
    2: "Qua",
    3: "Qui",
    4: "Sex",
    5: "Sáb",
    6: "Dom",
}

FAIXAS_TURNO = {
    "MANHA": "05h–11h59",
    "TARDE": "12h–17h59",
    "NOITE": "18h–22h59",
    "MADRUGADA": "23h–04h59",
}

ROTULOS_CURTOS_TURNO = {
    "MANHA": "Manhã",
    "TARDE": "Tarde",
    "NOITE": "Noite",
    "MADRUGADA": "Madrugada",
}

ISO_WEEK_RE = re.compile(r"^(\d{4})-W(\d{1,2})$")


def turno_atual_por_hora(hora_ref: time | None = None) -> str:
    """Retorna o código do turno correspondente ao horário atual ou informado."""
    hora = (hora_ref or timezone.localtime().time()).hour
    if 5 <= hora < 12:
        return AgendaAcao.Turno.MANHA
    if 12 <= hora < 18:
        return AgendaAcao.Turno.TARDE
    if 18 <= hora < 23:
        return AgendaAcao.Turno.NOITE
    return AgendaAcao.Turno.MADRUGADA


def resolver_inicio_semana(
    semana_str: str | None = None, hoje: date | None = None
) -> date:
    """Resolve uma string ISO ('2026-W49' ou 'YYYY-MM-DD') para a segunda-feira da semana."""
    ref = data_hoje_local(hoje)
    segunda_padrao = ref - timedelta(days=ref.weekday())
    texto = (semana_str or "").strip()
    if not texto:
        return segunda_padrao

    match_iso = ISO_WEEK_RE.match(texto)
    if match_iso:
        ano, sem = int(match_iso.group(1)), int(match_iso.group(2))
        try:
            return date.fromisocalendar(ano, sem, 1)
        except ValueError:
            return segunda_padrao

    try:
        data_ref = date.fromisoformat(texto)
        return data_ref - timedelta(days=data_ref.weekday())
    except ValueError:
        return segunda_padrao


def formatar_codigo_semana_iso(segunda: date) -> str:
    """Formata a segunda-feira de uma semana no padrão ISO 'YYYY-Www'."""
    iso = segunda.isocalendar()
    return f"{iso.year}-W{iso.week:02d}"


def obter_ultima_atualizacao_rede():
    """Retorna o timestamp mais recente de atualização entre agendas, locais e entidades."""
    candidatos = [
        AgendaAcao.objects.aggregate(m=Max("atualizado_em"))["m"],
        LocalAtuacao.objects.aggregate(m=Max("atualizado_em"))["m"],
        Entidade.objects.aggregate(m=Max("atualizado_em"))["m"],
    ]
    validos = [dt for dt in candidatos if dt is not None]
    return max(validos) if validos else None


def _filtrar_agendas_calendario(
    agendas: list[AgendaAcao],
    *,
    filtros=None,
    local_fixo: LocalAtuacao | None = None,
    entidade_fixa: Entidade | None = None,
) -> list[AgendaAcao]:
    params = filtros or {}
    local_id = local_fixo.id if local_fixo else None
    if local_id is None:
        raw_local = (params.get("local") or "").strip()
        if raw_local.isdigit():
            local_id = int(raw_local)

    entidade_id = entidade_fixa.id if entidade_fixa else None
    if entidade_id is None:
        raw_entidade = (params.get("entidade") or "").strip()
        if raw_entidade.isdigit():
            entidade_id = int(raw_entidade)

    regiao = (params.get("regiao") or "").strip()
    tipo_local = (params.get("tipo_local") or "").strip()
    turno = (params.get("turno") or "").strip()
    unidades_saude = (params.get("unidades_saude") or "").strip() == "1"
    sobreposicoes = (params.get("sobreposicoes") or "").strip() == "1"
    busca = (params.get("q") or "").strip().lower()

    resultado = []
    for ag in agendas:
        if local_id is not None and ag.local_id != local_id:
            continue
        if entidade_id is not None and ag.entidade_id != entidade_id:
            continue
        if regiao and ag.local.regiao != regiao:
            continue
        if tipo_local and ag.local.tipo != tipo_local:
            continue
        if turno and ag.turno != turno:
            continue
        if unidades_saude and not ag.local.eh_unidade_saude:
            continue
        if sobreposicoes and not getattr(ag, "em_sobreposicao", False):
            continue
        if busca:
            alvo = (
                f"{ag.entidade.nome} {ag.entidade.sigla} {ag.local.nome} "
                f"{ag.local.bairro} {ag.itens_detalhe}"
            ).lower()
            if busca not in alvo:
                continue
        resultado.append(ag)
    return resultado


def montar_calendario_semanal(
    *,
    semana_str: str | None = None,
    inicio_semana: date | None = None,
    filtros=None,
    local_fixo: LocalAtuacao | None = None,
    entidade_fixa: Entidade | None = None,
    hoje: date | None = None,
    hora_agora: time | None = None,
) -> dict:
    """
    Constrói a estrutura semanal (7 dias × 4 turnos e 7 dias × horários reais),
    mesclando ações recorrentes semanais com ações pontuais daquela semana exata e
    calculando sobreposições reais antes de aplicar filtros de visualização.
    """
    ref_hoje = data_hoje_local(hoje)
    turno_agora = turno_atual_por_hora(hora_agora)

    if inicio_semana is not None:
        segunda = inicio_semana - timedelta(days=inicio_semana.weekday())
    else:
        segunda = resolver_inicio_semana(semana_str, hoje=ref_hoje)
    domingo = segunda + timedelta(days=6)

    agendas_semana = list(
        AgendaAcao.objects.filter(
            ativa=True,
            entidade__ativa=True,
            local__ativo=True,
        )
        .filter(
            Q(frequencia=AgendaAcao.Frequencia.SEMANAL)
            | Q(
                frequencia=AgendaAcao.Frequencia.PONTUAL,
                data_especifica__gte=segunda,
                data_especifica__lte=domingo,
            )
        )
        .select_related("entidade", "local")
        .order_by("horario_inicio", "local__nome", "entidade__nome")
    )

    # Sobreposição calculada sobre todas as ações ativas da semana antes dos filtros
    slots_semana: dict[tuple[int, str, int], list[AgendaAcao]] = defaultdict(list)
    for ag in agendas_semana:
        dia_eff = (
            ag.data_especifica.weekday()
            if ag.frequencia == AgendaAcao.Frequencia.PONTUAL and ag.data_especifica
            else ag.dia_semana
        )
        if dia_eff is not None:
            slots_semana[(ag.local_id, ag.turno, dia_eff)].append(ag)

    ids_sobrepostos_semana: set[int] = set()
    for grupo in slots_semana.values():
        if len({a.entidade_id for a in grupo}) >= 2:
            ids_sobrepostos_semana.update(a.id for a in grupo)

    for ag in agendas_semana:
        ag.em_sobreposicao = ag.id in ids_sobrepostos_semana
        ag.eh_pontual = ag.frequencia == AgendaAcao.Frequencia.PONTUAL

    filtradas = _filtrar_agendas_calendario(
        agendas_semana,
        filtros=filtros,
        local_fixo=local_fixo,
        entidade_fixa=entidade_fixa,
    )

    por_dia: dict[int, list[AgendaAcao]] = defaultdict(list)
    por_celula_turno: dict[tuple[str, int], list[AgendaAcao]] = defaultdict(list)
    por_celula_hora: dict[tuple[int, int], list[AgendaAcao]] = defaultdict(list)

    for ag in filtradas:
        dia_eff = (
            ag.data_especifica.weekday()
            if ag.eh_pontual and ag.data_especifica
            else ag.dia_semana
        )
        if dia_eff is None:
            continue
        por_dia[dia_eff].append(ag)
        por_celula_turno[(ag.turno, dia_eff)].append(ag)
        if ag.horario_inicio is not None:
            por_celula_hora[(ag.horario_inicio.hour, dia_eff)].append(ag)

    dias_cabecalho = []
    for dia_cod, dia_nome in AgendaAcao.DiaSemana.choices:
        data_dia = segunda + timedelta(days=dia_cod)
        acoes_dia = sorted(
            por_dia.get(dia_cod, []),
            key=lambda x: (x.horario_inicio, x.local.nome),
        )
        dias_cabecalho.append(
            {
                "dia_semana": dia_cod,
                "nome_curto": NOMES_CURTOS_DIA[dia_cod],
                "nome_completo": dia_nome,
                "data": data_dia,
                "eh_hoje": data_dia == ref_hoje,
                "acoes_dia": acoes_dia,
                "total_acoes": len(acoes_dia),
            }
        )

    linhas_turnos = []
    slots_cobertos = 0
    for turno_cod, turno_nome in AgendaAcao.Turno.choices:
        celulas = []
        for dia_info in dias_cabecalho:
            dia_cod = dia_info["dia_semana"]
            data_dia = dia_info["data"]
            acoes_cel = sorted(
                por_celula_turno.get((turno_cod, dia_cod), []),
                key=lambda x: (x.horario_inicio, x.local.nome),
            )
            if acoes_cel:
                slots_cobertos += 1
            celulas.append(
                {
                    "dia_semana": dia_cod,
                    "dia_nome": dia_info["nome_completo"],
                    "dia_curto": dia_info["nome_curto"],
                    "data": data_dia,
                    "eh_hoje": dia_info["eh_hoje"],
                    "eh_agora": data_dia == ref_hoje and turno_cod == turno_agora,
                    "acoes": acoes_cel,
                    "livre": len(acoes_cel) == 0,
                    "tem_sobreposicao": any(a.em_sobreposicao for a in acoes_cel),
                }
            )
        linhas_turnos.append(
            {
                "turno_cod": turno_cod,
                "turno_nome": turno_nome,
                "turno_curto": ROTULOS_CURTOS_TURNO[turno_cod],
                "faixa_horaria": FAIXAS_TURNO[turno_cod],
                "celulas": celulas,
            }
        )

    horas_distintas = sorted(
        {ag.horario_inicio.hour for ag in filtradas if ag.horario_inicio is not None}
    )
    if not horas_distintas:
        horas_distintas = [7, 12, 19, 20]

    linhas_horarios = []
    for hora_int in horas_distintas:
        celulas_hora = []
        for dia_info in dias_cabecalho:
            dia_cod = dia_info["dia_semana"]
            acoes_hora = sorted(
                por_celula_hora.get((hora_int, dia_cod), []),
                key=lambda x: (x.horario_inicio, x.local.nome),
            )
            celulas_hora.append(
                {
                    "dia_semana": dia_cod,
                    "data": dia_info["data"],
                    "eh_hoje": dia_info["eh_hoje"],
                    "acoes": acoes_hora,
                    "livre": len(acoes_hora) == 0,
                    "tem_sobreposicao": any(a.em_sobreposicao for a in acoes_hora),
                }
            )
        linhas_horarios.append(
            {
                "hora_rotulo": f"{hora_int:02d}:00",
                "hora_int": hora_int,
                "celulas": celulas_hora,
            }
        )

    eh_semana_atual = segunda <= ref_hoje <= domingo
    total_slots = 28

    return {
        "segunda": segunda,
        "domingo": domingo,
        "semana_iso": formatar_codigo_semana_iso(segunda),
        "semana_anterior_iso": formatar_codigo_semana_iso(segunda - timedelta(days=7)),
        "proxima_semana_iso": formatar_codigo_semana_iso(segunda + timedelta(days=7)),
        "semana_hoje_iso": formatar_codigo_semana_iso(ref_hoje),
        "eh_semana_atual": eh_semana_atual,
        "dia_mobile_inicial": ref_hoje.weekday() if eh_semana_atual else 0,
        "turno_agora": turno_agora,
        "dias_cabecalho": dias_cabecalho,
        "linhas_turnos": linhas_turnos,
        "linhas_horarios": linhas_horarios,
        "slots_cobertos": slots_cobertos,
        "total_slots": total_slots,
        "percentual_cobertura": round(slots_cobertos * 100 / total_slots),
        "total_acoes_semana": len(filtradas),
        "total_sobreposicoes_semana": sum(1 for ag in filtradas if ag.em_sobreposicao),
    }
