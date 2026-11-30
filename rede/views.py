"""Views públicas e API de mapeamento da Conexão Comunitária (Feira de Santana - BA)."""

from collections import defaultdict

from django.conf import settings
from django.db import connection
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_GET

from rede.models import AgendaAcao, Entidade, LocalAtuacao
from rede.services import (
    META_STATUS_COBERTURA,
    StatusCobertura,
    buscar_agendas_vigentes,
    construir_panorama_territorial,
    mapear_sobreposicoes_vigentes,
)


@require_GET
def healthz(request):
    """Endpoint de verificação de saúde para Docker, K3s e Nginx."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
        return JsonResponse(
            {
                "status": "ok",
                "service": "conexao-comunitaria",
                "database": "connected",
            },
            status=200,
        )
    except Exception as exc:
        return JsonResponse(
            {
                "status": "error",
                "service": "conexao-comunitaria",
                "detail": str(exc),
            },
            status=503,
        )


def _filtrar_locais_enriquecidos(
    locais: list[LocalAtuacao], params
) -> list[LocalAtuacao]:
    status_filtro = (params.get("status") or "").strip()
    regiao_filtro = (params.get("regiao") or "").strip()
    tipo_filtro = (params.get("tipo") or "").strip()
    turno_filtro = (params.get("turno") or "").strip()
    dia_filtro = (params.get("dia_semana") or "").strip()
    entidade_filtro = (params.get("entidade") or "").strip()
    unidades_saude = (params.get("unidades_saude") or "").strip() == "1"
    busca = (params.get("q") or "").strip().lower()

    dia_int = int(dia_filtro) if dia_filtro.isdigit() else None
    entidade_int = int(entidade_filtro) if entidade_filtro.isdigit() else None

    filtrados = []
    for loc in locais:
        if status_filtro and loc.status_meta["codigo"] != status_filtro:
            continue
        if regiao_filtro and loc.regiao != regiao_filtro:
            continue
        if tipo_filtro and loc.tipo != tipo_filtro:
            continue
        if unidades_saude and not loc.eh_unidade_saude:
            continue
        if busca:
            texto_alvo = f"{loc.nome} {loc.bairro} {loc.endereco_referencia}".lower()
            if busca not in texto_alvo:
                continue

        if turno_filtro or dia_int is not None or entidade_int is not None:
            acoes_compativeis = [
                ag
                for ag in loc.agendas_vigentes_lista
                if (not turno_filtro or ag.turno == turno_filtro)
                and (dia_int is None or ag.dia_semana == dia_int)
                and (entidade_int is None or ag.entidade_id == entidade_int)
            ]
            # Se o filtro for especificamente por DESASSISTIDO + turno/dia, mostra locais livres naquele turno/dia!
            if status_filtro == StatusCobertura.DESASSISTIDO:
                if acoes_compativeis:
                    continue
            elif not acoes_compativeis:
                continue

        filtrados.append(loc)

    return filtrados


def _serializar_local_mapa(loc: LocalAtuacao) -> dict:
    return {
        "id": loc.id,
        "nome": loc.nome,
        "slug": loc.slug,
        "url_detalhe": f"/locais/{loc.slug}/",
        "tipo": loc.tipo,
        "tipo_display": loc.get_tipo_display(),
        "eh_unidade_saude": loc.eh_unidade_saude,
        "bairro": loc.bairro,
        "regiao": loc.regiao,
        "regiao_display": loc.get_regiao_display(),
        "endereco_referencia": loc.endereco_referencia,
        "latitude": float(loc.latitude),
        "longitude": float(loc.longitude),
        "concentracao_display": loc.get_concentracao_estimada_display(),
        "necessita_assistencia_urgente": loc.necessita_assistencia_urgente,
        "turnos_desassistidos": loc.turnos_desassistidos,
        "observacoes_publicas": loc.observacoes_publicas,
        "status_codigo": loc.status_meta["codigo"],
        "status_rotulo": loc.status_meta["rotulo"],
        "cor_hex": loc.status_meta["cor_hex"],
        "total_acoes": loc.total_acoes_vigentes,
        "acoes": [
            {
                "id": ag.id,
                "entidade_nome": ag.entidade.nome,
                "entidade_slug": ag.entidade.slug,
                "eh_voluntaria": ag.entidade.eh_voluntaria,
                "frequencia": ag.frequencia,
                "resumo_quando": ag.resumo_quando,
                "turno": ag.turno,
                "turno_display": ag.get_turno_display(),
                "resumo_horario": ag.resumo_horario,
                "tipo_alimentacao_display": ag.get_tipo_alimentacao_display(),
                "itens_detalhe": ag.itens_detalhe,
                "refeicoes_estimadas": ag.refeicoes_estimadas,
                "em_sobreposicao": getattr(ag, "em_sobreposicao", False),
            }
            for ag in loc.agendas_vigentes_lista
        ],
    }


@require_GET
def home(request):
    panorama = construir_panorama_territorial()
    entidades_ativas = Entidade.objects.filter(ativa=True)
    total_porcoes = sum(ag.refeicoes_estimadas for ag in panorama["agendas"])

    context = {
        "panorama": panorama,
        "total_entidades": entidades_ativas.count(),
        "total_locais": len(panorama["locais"]),
        "total_acoes": len(panorama["agendas"]),
        "total_porcoes": total_porcoes,
        "contagem_status": panorama["contagem_status"],
        "locais_prioritarios": panorama["locais_precisando_apoio"][:6],
        "alertas_sobreposicao": panorama["alertas_sobreposicao"][:4],
        "entidades_destaque": entidades_ativas.prefetch_related("agendas__local")[:6],
        "locais_mapa_json": [_serializar_local_mapa(loc) for loc in panorama["locais"]],
        "centro_lat": settings.FEIRA_DE_SANTANA_LAT,
        "centro_lng": settings.FEIRA_DE_SANTANA_LNG,
        "centro_zoom": settings.FEIRA_DE_SANTANA_ZOOM,
    }
    return render(request, "rede/home.html", context)


@require_GET
def mapa_cobertura(request):
    panorama = construir_panorama_territorial()
    locais_filtrados = _filtrar_locais_enriquecidos(panorama["locais"], request.GET)

    context = {
        "locais": locais_filtrados,
        "total_locais_filtrados": len(locais_filtrados),
        "contagem_status": panorama["contagem_status"],
        "meta_status": META_STATUS_COBERTURA,
        "regioes": LocalAtuacao.Regiao.choices,
        "tipos_local": LocalAtuacao.TipoLocal.choices,
        "turnos": AgendaAcao.Turno.choices,
        "dias_semana": AgendaAcao.DiaSemana.choices,
        "entidades": Entidade.objects.filter(ativa=True).order_by("nome"),
        "filtros": request.GET,
        "locais_mapa_json": [_serializar_local_mapa(loc) for loc in locais_filtrados],
        "centro_lat": settings.FEIRA_DE_SANTANA_LAT,
        "centro_lng": settings.FEIRA_DE_SANTANA_LNG,
        "centro_zoom": settings.FEIRA_DE_SANTANA_ZOOM,
    }
    if request.htmx:
        return render(request, "rede/partials/lista_locais_mapa.html", context)
    return render(request, "rede/mapa.html", context)


@require_GET
def api_mapa_locais(request):
    panorama = construir_panorama_territorial()
    locais_filtrados = _filtrar_locais_enriquecidos(panorama["locais"], request.GET)
    resumo_filtrado = {
        StatusCobertura.ASSISTIDO: 0,
        StatusCobertura.SOBREPOSTO: 0,
        StatusCobertura.PARCIAL_PRIORITARIO: 0,
        StatusCobertura.DESASSISTIDO: 0,
    }
    for loc in locais_filtrados:
        resumo_filtrado[loc.status_meta["codigo"]] += 1

    return JsonResponse(
        {
            "total": len(locais_filtrados),
            "resumo": resumo_filtrado,
            "locais": [_serializar_local_mapa(loc) for loc in locais_filtrados],
        }
    )


@require_GET
def grade_agendas(request):
    agendas_todas = list(buscar_agendas_vigentes())
    alertas, sobrepostas_ids, _ = mapear_sobreposicoes_vigentes(agendas_todas)

    turno = (request.GET.get("turno") or "").strip()
    dia_str = (request.GET.get("dia_semana") or "").strip()
    regiao = (request.GET.get("regiao") or "").strip()
    tipo_local = (request.GET.get("tipo_local") or "").strip()
    entidade_str = (request.GET.get("entidade") or "").strip()
    unidades_saude = (request.GET.get("unidades_saude") or "").strip() == "1"
    apenas_sobreposicoes = (request.GET.get("sobreposicoes") or "").strip() == "1"

    dia_int = int(dia_str) if dia_str.isdigit() else None
    entidade_int = int(entidade_str) if entidade_str.isdigit() else None

    filtradas = []
    for ag in agendas_todas:
        ag.em_sobreposicao = ag.id in sobrepostas_ids
        if turno and ag.turno != turno:
            continue
        if dia_int is not None and ag.dia_semana != dia_int:
            continue
        if regiao and ag.local.regiao != regiao:
            continue
        if tipo_local and ag.local.tipo != tipo_local:
            continue
        if unidades_saude and not ag.local.eh_unidade_saude:
            continue
        if entidade_int is not None and ag.entidade_id != entidade_int:
            continue
        if apenas_sobreposicoes and not ag.em_sobreposicao:
            continue
        filtradas.append(ag)

    semanais_por_dia = []
    agrupadas_dia: dict[int, list[AgendaAcao]] = defaultdict(list)
    pontuais = []
    for ag in filtradas:
        if ag.frequencia == AgendaAcao.Frequencia.PONTUAL:
            pontuais.append(ag)
        elif ag.dia_semana is not None:
            agrupadas_dia[ag.dia_semana].append(ag)

    for valor_dia, nome_dia in AgendaAcao.DiaSemana.choices:
        if dia_int is not None and valor_dia != dia_int:
            continue
        itens = sorted(
            agrupadas_dia.get(valor_dia, []),
            key=lambda x: (x.horario_inicio, x.local.nome),
        )
        semanais_por_dia.append(
            {
                "dia_valor": valor_dia,
                "dia_nome": nome_dia,
                "acoes": itens,
            }
        )

    pontuais.sort(key=lambda x: (x.data_especifica, x.horario_inicio))

    context = {
        "semanais_por_dia": semanais_por_dia,
        "pontuais": pontuais,
        "total_filtradas": len(filtradas),
        "alertas_sobreposicao": alertas,
        "turnos": AgendaAcao.Turno.choices,
        "dias_semana": AgendaAcao.DiaSemana.choices,
        "regioes": LocalAtuacao.Regiao.choices,
        "tipos_local": LocalAtuacao.TipoLocal.choices,
        "entidades": Entidade.objects.filter(ativa=True).order_by("nome"),
        "filtros": request.GET,
    }
    if request.htmx:
        return render(request, "rede/partials/conteudo_agendas.html", context)
    return render(request, "rede/agendas.html", context)


@require_GET
def lista_entidades(request):
    natureza = (request.GET.get("natureza") or "").strip()
    voluntaria = (request.GET.get("voluntaria") or "").strip()
    busca = (request.GET.get("q") or "").strip()

    qs = (
        Entidade.objects.filter(ativa=True)
        .annotate(
            total_acoes_ativas=Count(
                "agendas",
                filter=Q(agendas__ativa=True, agendas__local__ativo=True),
            ),
            total_locais_distintos=Count(
                "agendas__local",
                filter=Q(agendas__ativa=True, agendas__local__ativo=True),
                distinct=True,
            ),
        )
        .order_by("nome")
    )

    if natureza:
        qs = qs.filter(natureza=natureza)
    if voluntaria == "1":
        qs = qs.filter(eh_voluntaria=True)
    elif voluntaria == "0":
        qs = qs.filter(eh_voluntaria=False)
    if busca:
        qs = qs.filter(
            Q(nome__icontains=busca)
            | Q(sigla__icontains=busca)
            | Q(itens_fornecidos__icontains=busca)
            | Q(bairro_base__icontains=busca)
        )

    context = {
        "entidades": qs,
        "naturezas": Entidade.Natureza.choices,
        "filtros": request.GET,
    }
    return render(request, "rede/entidades.html", context)


@require_GET
def detalhe_entidade(request, slug: str):
    entidade = get_object_or_404(Entidade, slug=slug, ativa=True)
    agendas_todas = list(buscar_agendas_vigentes())
    _, sobrepostas_ids, _ = mapear_sobreposicoes_vigentes(agendas_todas)

    agendas_entidade = [ag for ag in agendas_todas if ag.entidade_id == entidade.id]
    for ag in agendas_entidade:
        ag.em_sobreposicao = ag.id in sobrepostas_ids

    locais_atendidos = sorted(
        {ag.local for ag in agendas_entidade}, key=lambda loc: loc.nome
    )

    context = {
        "entidade": entidade,
        "agendas": agendas_entidade,
        "locais_atendidos": locais_atendidos,
    }
    return render(request, "rede/detalhe_entidade.html", context)


@require_GET
def detalhe_local(request, slug: str):
    local = get_object_or_404(LocalAtuacao, slug=slug, ativo=True)
    panorama = construir_panorama_territorial()
    local_enriquecido = next(
        (loc for loc in panorama["locais"] if loc.id == local.id), local
    )

    acoes_local = getattr(local_enriquecido, "agendas_vigentes_lista", [])

    # Constrói matriz visual Turno x Dia da Semana para mostrar vagas livres vs ocupadas
    matriz_turnos = []
    for turno_cod, turno_nome in AgendaAcao.Turno.choices:
        colunas_dias = []
        for dia_cod, dia_nome in AgendaAcao.DiaSemana.choices:
            acoes_celula = [
                ag
                for ag in acoes_local
                if ag.turno == turno_cod and ag.dia_semana == dia_cod
            ]
            entidades_distintas = {ag.entidade_id for ag in acoes_celula}
            colunas_dias.append(
                {
                    "dia_cod": dia_cod,
                    "dia_nome": dia_nome,
                    "acoes": acoes_celula,
                    "livre": len(acoes_celula) == 0,
                    "sobreposto": len(entidades_distintas) >= 2,
                }
            )
        matriz_turnos.append(
            {
                "turno_cod": turno_cod,
                "turno_nome": turno_nome,
                "dias": colunas_dias,
            }
        )

    context = {
        "local": local_enriquecido,
        "acoes": acoes_local,
        "matriz_turnos": matriz_turnos,
        "dias_semana": AgendaAcao.DiaSemana.choices,
        "local_mapa_json": _serializar_local_mapa(local_enriquecido),
    }
    return render(request, "rede/detalhe_local.html", context)


@require_GET
def sobre_lgpd(request):
    return render(request, "rede/sobre.html")
