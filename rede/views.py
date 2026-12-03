"""Views públicas e API de mapeamento da Conexão Comunitária (Feira de Santana - BA)."""

from collections import defaultdict
from urllib.parse import urlencode

from django.conf import settings
from django.db import connection
from django.db.models import Count, Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET
from django.views.decorators.vary import vary_on_headers

from rede.ical import (
    gerar_conteudo_ical,
    gerar_texto_whatsapp_acao,
    gerar_url_whatsapp_semana,
)
from rede.models import AgendaAcao, Entidade, LocalAtuacao
from rede.services import (
    META_STATUS_COBERTURA,
    StatusCobertura,
    agendas_colidem_na_janela,
    buscar_agendas_vigentes,
    construir_panorama_territorial,
    mapear_sobreposicoes_vigentes,
    montar_calendario_semanal,
    turno_atual_por_hora,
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
    atalho = (params.get("atalho") or "").strip()

    dia_int = int(dia_filtro) if dia_filtro.isdigit() else None
    entidade_int = int(entidade_filtro) if entidade_filtro.isdigit() else None

    if atalho == "agora":
        if dia_int is None:
            dia_int = timezone.localdate().weekday()
        if not turno_filtro:
            turno_filtro = turno_atual_por_hora()
    elif atalho == "hoje_noite":
        if dia_int is None:
            dia_int = timezone.localdate().weekday()
        if not turno_filtro:
            turno_filtro = AgendaAcao.Turno.NOITE
    elif atalho == "hoje":
        if dia_int is None:
            dia_int = timezone.localdate().weekday()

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
@vary_on_headers("HX-Request")
def mapa_cobertura(request):
    panorama = construir_panorama_territorial()
    locais_filtrados = _filtrar_locais_enriquecidos(panorama["locais"], request.GET)

    filtros_efetivos = request.GET.copy()
    atalho = (filtros_efetivos.get("atalho") or "").strip()
    if atalho == "agora":
        if not (filtros_efetivos.get("dia_semana") or "").strip():
            filtros_efetivos["dia_semana"] = str(timezone.localdate().weekday())
        if not (filtros_efetivos.get("turno") or "").strip():
            filtros_efetivos["turno"] = turno_atual_por_hora()
    elif atalho == "hoje_noite":
        if not (filtros_efetivos.get("dia_semana") or "").strip():
            filtros_efetivos["dia_semana"] = str(timezone.localdate().weekday())
        if not (filtros_efetivos.get("turno") or "").strip():
            filtros_efetivos["turno"] = AgendaAcao.Turno.NOITE
    elif atalho == "hoje":
        if not (filtros_efetivos.get("dia_semana") or "").strip():
            filtros_efetivos["dia_semana"] = str(timezone.localdate().weekday())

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
        "filtros": filtros_efetivos,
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
@vary_on_headers("HX-Request")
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
    na_sede = (request.GET.get("na_sede") or "").strip() == "1"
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
    if na_sede:
        qs = qs.filter(atende_na_sede=True)
    if busca:
        qs = qs.filter(
            Q(nome__icontains=busca)
            | Q(sigla__icontains=busca)
            | Q(endereco_sede__icontains=busca)
            | Q(itens_fornecidos__icontains=busca)
            | Q(locais_distribuicao_resumo__icontains=busca)
            | Q(frequencia_atuacao__icontains=busca)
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
    calendario = montar_calendario_semanal(
        semana_str=request.GET.get("semana"),
        entidade_fixa=entidade,
    )
    url_entidade = request.build_absolute_uri()
    whatsapp_url = gerar_url_whatsapp_semana(
        f"Agenda da entidade {entidade.nome}",
        len(agendas_entidade),
        url_entidade,
    )

    context = {
        "entidade": entidade,
        "agendas": agendas_entidade,
        "locais_atendidos": locais_atendidos,
        "calendario": calendario,
        "whatsapp_url": whatsapp_url,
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
    calendario = montar_calendario_semanal(
        semana_str=request.GET.get("semana"),
        local_fixo=local_enriquecido,
    )
    whatsapp_url = gerar_url_whatsapp_semana(
        f"Cobertura em {local.nome} ({local.bairro})",
        calendario["total_acoes_semana"],
        request.build_absolute_uri(),
    )

    # Constrói matriz visual Turno x Dia da Semana alinhada com a semana do calendário
    matriz_turnos = []
    for linha in calendario["linhas_turnos"]:
        colunas_dias = []
        for cel in linha["celulas"]:
            acoes_celula = cel["acoes"]
            entidades_distintas = {ag.entidade_id for ag in acoes_celula}
            colunas_dias.append(
                {
                    "dia_cod": cel["dia_semana"],
                    "dia_nome": cel["dia_nome"],
                    "acoes": acoes_celula,
                    "livre": cel["livre"],
                    "sobreposto": len(entidades_distintas) >= 2,
                }
            )
        matriz_turnos.append(
            {
                "turno_cod": linha["turno_cod"],
                "turno_nome": linha["turno_nome"],
                "dias": colunas_dias,
            }
        )

    context = {
        "local": local_enriquecido,
        "acoes": acoes_local,
        "matriz_turnos": matriz_turnos,
        "calendario": calendario,
        "whatsapp_url": whatsapp_url,
        "dias_semana": AgendaAcao.DiaSemana.choices,
        "local_mapa_json": _serializar_local_mapa(local_enriquecido),
    }
    return render(request, "rede/detalhe_local.html", context)


def _montar_querystring_sem(params, ignorar: tuple[str, ...]) -> str:
    pares = []
    for k, v in params.items():
        if k in ignorar or not str(v).strip():
            continue
        pares.append((k, v))
    return urlencode(pares)


@require_GET
@vary_on_headers("HX-Request")
def calendario_semanal(request):
    modo = (request.GET.get("modo") or "turnos").strip()
    if modo not in {"turnos", "horarios"}:
        modo = "turnos"

    calendario = montar_calendario_semanal(
        semana_str=request.GET.get("semana"),
        filtros=request.GET,
    )
    qs_sem_semana = _montar_querystring_sem(request.GET, ("semana",))
    qs_sem_modo = _montar_querystring_sem(request.GET, ("modo",))
    qs_ical = _montar_querystring_sem(request.GET, ("semana", "modo"))

    whatsapp_url = gerar_url_whatsapp_semana(
        f"Calendário Semanal ({calendario['segunda'].strftime('%d/%m')} a {calendario['domingo'].strftime('%d/%m')})",
        calendario["total_acoes_semana"],
        request.build_absolute_uri(),
    )

    context = {
        "calendario": calendario,
        "modo": modo,
        "qs_sem_semana": qs_sem_semana,
        "qs_sem_modo": qs_sem_modo,
        "qs_ical": qs_ical,
        "whatsapp_url": whatsapp_url,
        "turnos": AgendaAcao.Turno.choices,
        "regioes": LocalAtuacao.Regiao.choices,
        "tipos_local": LocalAtuacao.TipoLocal.choices,
        "entidades": Entidade.objects.filter(ativa=True).order_by("nome"),
        "locais": LocalAtuacao.objects.filter(ativo=True).order_by("nome"),
        "filtros": request.GET,
    }
    if request.htmx and request.headers.get("HX-Target") == "container-calendario":
        resp = render(request, "rede/partials/grade_calendario.html", context)
    else:
        resp = render(request, "rede/calendario.html", context)

    if request.GET:
        resp["X-Robots-Tag"] = "noindex, nofollow"
    return resp


@require_GET
def detalhe_acao_modal(request, pk: int):
    ag = get_object_or_404(
        AgendaAcao.objects.select_related("entidade", "local"),
        pk=pk,
        ativa=True,
        entidade__ativa=True,
        local__ativo=True,
    )
    agendas_todas = list(buscar_agendas_vigentes())
    _, sobrepostas_ids, _ = mapear_sobreposicoes_vigentes(agendas_todas)
    ag.em_sobreposicao = ag.id in sobrepostas_ids

    concorrentes = [
        outra
        for outra in agendas_todas
        if agendas_colidem_na_janela(ag, outra) and outra.entidade_id != ag.entidade_id
    ]

    return render(
        request,
        "rede/partials/modal_acao.html",
        {
            "acao": ag,
            "concorrentes": concorrentes,
            "whatsapp_url": gerar_texto_whatsapp_acao(
                ag,
                base_url=request.build_absolute_uri("/")[:-1],
            ),
        },
    )


def _filtrar_agendas_ical(request):
    qs = buscar_agendas_vigentes().order_by("dia_semana", "horario_inicio")
    regiao = (request.GET.get("regiao") or "").strip()
    tipo_local = (request.GET.get("tipo_local") or "").strip()
    turno = (request.GET.get("turno") or "").strip()
    entidade = (request.GET.get("entidade") or "").strip()
    local = (request.GET.get("local") or "").strip()
    unidades_saude = (request.GET.get("unidades_saude") or "").strip() == "1"

    if regiao:
        qs = qs.filter(local__regiao=regiao)
    if tipo_local:
        qs = qs.filter(local__tipo=tipo_local)
    if turno:
        qs = qs.filter(turno=turno)
    if entidade.isdigit():
        qs = qs.filter(entidade_id=int(entidade))
    if local.isdigit():
        qs = qs.filter(local_id=int(local))
    if unidades_saude:
        qs = qs.filter(
            local__tipo__in=[
                LocalAtuacao.TipoLocal.UPA,
                LocalAtuacao.TipoLocal.HOSPITAL,
            ]
        )
    return list(qs)


@require_GET
def ical_geral(request):
    agendas = _filtrar_agendas_ical(request)
    conteudo = gerar_conteudo_ical(
        agendas,
        nome_calendario="Conexão Comunitária — Feira de Santana",
        base_url=request.build_absolute_uri("/")[:-1],
    )
    resp = HttpResponse(conteudo, content_type="text/calendar; charset=utf-8")
    resp["Content-Disposition"] = 'attachment; filename="conexao-comunitaria-feira.ics"'
    return resp


@require_GET
def ical_entidade(request, slug: str):
    entidade = get_object_or_404(Entidade, slug=slug, ativa=True)
    agendas = list(
        buscar_agendas_vigentes()
        .filter(entidade=entidade)
        .order_by("dia_semana", "horario_inicio")
    )
    conteudo = gerar_conteudo_ical(
        agendas,
        nome_calendario=f"{entidade.nome} — Conexão Comunitária",
        base_url=request.build_absolute_uri("/")[:-1],
    )
    resp = HttpResponse(conteudo, content_type="text/calendar; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="agenda-{entidade.slug}.ics"'
    return resp


@require_GET
def ical_local(request, slug: str):
    local = get_object_or_404(LocalAtuacao, slug=slug, ativo=True)
    agendas = list(
        buscar_agendas_vigentes()
        .filter(local=local)
        .order_by("dia_semana", "horario_inicio")
    )
    conteudo = gerar_conteudo_ical(
        agendas,
        nome_calendario=f"{local.nome} — Conexão Comunitária",
        base_url=request.build_absolute_uri("/")[:-1],
    )
    resp = HttpResponse(conteudo, content_type="text/calendar; charset=utf-8")
    resp["Content-Disposition"] = f'attachment; filename="local-{local.slug}.ics"'
    return resp


@require_GET
def busca_global(request):
    termo = (request.GET.get("q") or "").strip()
    entidades = []
    locais = []
    agendas = []

    if termo:
        termo_lower = termo.lower()
        entidades = list(
            Entidade.objects.filter(ativa=True)
            .filter(
                Q(nome__icontains=termo)
                | Q(sigla__icontains=termo)
                | Q(endereco_sede__icontains=termo)
                | Q(itens_fornecidos__icontains=termo)
                | Q(locais_distribuicao_resumo__icontains=termo)
                | Q(frequencia_atuacao__icontains=termo)
                | Q(bairro_base__icontains=termo)
            )
            .order_by("nome")[:20]
        )
        panorama = construir_panorama_territorial()
        locais = [
            loc
            for loc in panorama["locais"]
            if termo_lower
            in f"{loc.nome} {loc.bairro} {loc.endereco_referencia} {loc.get_regiao_display()}".lower()
        ][:20]
        agendas = [
            ag
            for ag in panorama["agendas"]
            if termo_lower
            in f"{ag.entidade.nome} {ag.local.nome} {ag.local.bairro} {ag.itens_detalhe} {ag.get_tipo_alimentacao_display()}".lower()
        ][:25]

    return render(
        request,
        "rede/busca.html",
        {
            "termo": termo,
            "entidades": entidades,
            "locais": locais,
            "agendas": agendas,
            "total_resultados": len(entidades) + len(locais) + len(agendas),
        },
    )


@require_GET
def pwa_manifest(request):
    manifesto = {
        "name": "Conexão Comunitária · Feira de Santana",
        "short_name": "Conexão FSA",
        "description": (
            "Rede colaborativa de entidades e voluntários no combate à insegurança "
            "alimentar em Feira de Santana - BA."
        ),
        "start_url": "/agendas/calendario/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#fafaf9",
        "theme_color": "#d97706",
        "lang": "pt-BR",
        "icons": [
            {
                "src": "/static/img/icon.svg",
                "sizes": "any",
                "type": "image/svg+xml",
                "purpose": "any maskable",
            }
        ],
    }
    return JsonResponse(
        manifesto,
        content_type="application/manifest+json; charset=utf-8",
    )


@require_GET
def pwa_service_worker(request):
    js = """
const CACHE_NAME = "conexao-fsa-public-v2";
const PUBLIC_SHELL = [
  "/",
  "/agendas/",
  "/agendas/calendario/",
  "/mapa/",
  "/entidades/",
  "/static/css/output.css",
  "/static/js/mapa_publico.js",
  "/static/img/icon.svg"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(PUBLIC_SHELL)).catch(() => null)
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  if (req.headers.get("HX-Request")) return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (
    url.pathname.startsWith("/painel/") ||
    url.pathname.startsWith("/admin/") ||
    url.pathname.startsWith("/api/") ||
    url.pathname === "/healthz/" ||
    url.pathname.endsWith(".ics")
  ) return;

  event.respondWith(
    fetch(req)
      .then((resp) => {
        if (resp && resp.ok && resp.type === "basic") {
          const clone = resp.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(req, clone));
        }
        return resp;
      })
      .catch(() => caches.match(req))
  );
});
""".strip()
    resp = HttpResponse(js, content_type="application/javascript; charset=utf-8")
    resp["Service-Worker-Allowed"] = "/"
    return resp


@require_GET
def robots_txt(request):
    """Orienta crawlers a não indexarem loops infinitos de paginação/filtros por semana."""
    conteudo = "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "Disallow: /painel/",
            "Disallow: /admin/",
            "Disallow: /agendas/calendario/?",
            "Disallow: /agendas/?",
            "Disallow: /mapa/?",
            "Disallow: /busca/?",
        ]
    )
    return HttpResponse(conteudo + "\n", content_type="text/plain; charset=utf-8")


@require_GET
def sobre_lgpd(request):
    return render(request, "rede/sobre.html")
