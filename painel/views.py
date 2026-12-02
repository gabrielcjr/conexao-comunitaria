"""Views administrativas protegidas da Conexão Comunitária."""

from datetime import date
from functools import wraps
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from painel.forms import (
    INPUT_CSS,
    AgendaEdicaoForm,
    AgendaMultiLocalCreateForm,
    EntidadeForm,
    LocalAtuacaoForm,
)
from rede.models import AgendaAcao, Entidade, LocalAtuacao
from rede.services import (
    construir_panorama_territorial,
    montar_calendario_semanal,
    verificar_sobreposicao_candidata,
)


def equipe_administrativa_obrigatoria(view_func):
    """Restringe acesso exclusivamente a usuários autenticados da equipe administrativa (is_staff)."""

    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_authenticated:
            login_url = reverse("painel:login")
            return redirect(f"{login_url}?next={request.get_full_path()}")
        if not request.user.is_staff:
            raise PermissionDenied("Acesso restrito à equipe administrativa.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def _querystring_sem_page(request) -> str:
    pares = [(k, v) for k, v in request.GET.items() if k != "page" and str(v).strip()]
    return urlencode(pares)


class PainelLoginView(auth_views.LoginView):
    template_name = "painel/login.html"
    redirect_authenticated_user = True

    def get_form(self, form_class=None):
        form = super().get_form(form_class)
        for campo in form.fields.values():
            campo.widget.attrs["class"] = INPUT_CSS
        return form


class PainelLogoutView(auth_views.LogoutView):
    next_page = "rede:home"


@equipe_administrativa_obrigatoria
def dashboard(request):
    panorama = construir_panorama_territorial()
    context = {
        "total_entidades": Entidade.objects.count(),
        "entidades_ativas": Entidade.objects.filter(ativa=True).count(),
        "entidades_pendentes": Entidade.objects.filter(
            pendente_confirmacao=True
        ).count(),
        "total_locais": LocalAtuacao.objects.count(),
        "total_agendas": AgendaAcao.objects.filter(ativa=True).count(),
        "contagem_status": panorama["contagem_status"],
        "alertas_sobreposicao": panorama["alertas_sobreposicao"],
        "locais_precisando_apoio": panorama["locais_precisando_apoio"],
        "ultimas_agendas": AgendaAcao.objects.select_related(
            "entidade", "local"
        ).order_by("-criado_em")[:8],
    }
    return render(request, "painel/dashboard.html", context)


# ==============================================================================
# Gestão de Entidades
# ==============================================================================
@equipe_administrativa_obrigatoria
def entidades_lista(request):
    busca = (request.GET.get("q") or "").strip()
    pendentes = (request.GET.get("pendentes") or "").strip() == "1"
    qs = Entidade.objects.all().order_by("-ativa", "pendente_confirmacao", "nome")
    if pendentes:
        qs = qs.filter(pendente_confirmacao=True)
    if busca:
        qs = qs.filter(
            Q(nome__icontains=busca)
            | Q(sigla__icontains=busca)
            | Q(endereco_sede__icontains=busca)
            | Q(itens_fornecidos__icontains=busca)
            | Q(locais_distribuicao_resumo__icontains=busca)
            | Q(bairro_base__icontains=busca)
        )
    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "painel/entidades_lista.html",
        {
            "entidades": page_obj,
            "page_obj": page_obj,
            "busca": busca,
            "qs_filtros": _querystring_sem_page(request),
            "pendentes": pendentes,
            "total_pendentes": Entidade.objects.filter(
                pendente_confirmacao=True
            ).count(),
        },
    )


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def entidade_criar(request):
    form = EntidadeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        entidade = form.save()
        messages.success(request, f"Entidade «{entidade.nome}» cadastrada com sucesso.")
        return redirect("painel:entidades_lista")
    return render(
        request,
        "painel/form_entidade.html",
        {"form": form, "titulo_pagina": "Cadastrar Nova Entidade"},
    )


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def entidade_editar(request, pk: int):
    entidade = get_object_or_404(Entidade, pk=pk)
    form = EntidadeForm(request.POST or None, instance=entidade)
    if request.method == "POST" and form.is_valid():
        entidade = form.save()
        messages.success(request, f"Dados de «{entidade.nome}» atualizados.")
        return redirect("painel:entidades_lista")
    return render(
        request,
        "painel/form_entidade.html",
        {
            "form": form,
            "entidade": entidade,
            "titulo_pagina": f"Editar Entidade — {entidade.nome}",
        },
    )


@equipe_administrativa_obrigatoria
@require_POST
def entidade_alternar_status(request, pk: int):
    entidade = get_object_or_404(Entidade, pk=pk)
    entidade.ativa = not entidade.ativa
    entidade.save(update_fields=["ativa", "atualizado_em"])
    estado = "ativada" if entidade.ativa else "desativada"
    messages.info(request, f"Entidade «{entidade.nome}» foi {estado}.")
    return redirect("painel:entidades_lista")


# ==============================================================================
# Gestão de Locais de Atuação (com Mapa Interativo Click-to-Pin)
# ==============================================================================
@equipe_administrativa_obrigatoria
def locais_lista(request):
    panorama = construir_panorama_territorial()
    mapa_meta = {loc.id: loc.status_meta for loc in panorama["locais"]}
    busca = (request.GET.get("q") or "").strip()
    qs = LocalAtuacao.objects.all().order_by("-ativo", "nome")
    if busca:
        qs = qs.filter(
            Q(nome__icontains=busca)
            | Q(bairro__icontains=busca)
            | Q(endereco_referencia__icontains=busca)
        )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    for loc in page_obj:
        loc.status_meta = mapa_meta.get(loc.id)

    return render(
        request,
        "painel/locais_lista.html",
        {
            "locais": page_obj,
            "page_obj": page_obj,
            "busca": busca,
            "qs_filtros": _querystring_sem_page(request),
        },
    )


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def local_criar(request):
    initial = {}
    if request.method == "GET":
        initial = {
            "latitude": settings.FEIRA_DE_SANTANA_LAT,
            "longitude": settings.FEIRA_DE_SANTANA_LNG,
        }
    form = LocalAtuacaoForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        local = form.save()
        messages.success(
            request, f"Local «{local.nome}» cadastrado no mapa com sucesso."
        )
        return redirect("painel:locais_lista")
    return render(
        request,
        "painel/form_local.html",
        {
            "form": form,
            "titulo_pagina": "Cadastrar Novo Local de Atuação",
            "centro_lat": settings.FEIRA_DE_SANTANA_LAT,
            "centro_lng": settings.FEIRA_DE_SANTANA_LNG,
        },
    )


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def local_editar(request, pk: int):
    local = get_object_or_404(LocalAtuacao, pk=pk)
    form = LocalAtuacaoForm(request.POST or None, instance=local)
    if request.method == "POST" and form.is_valid():
        local = form.save()
        messages.success(request, f"Local «{local.nome}» atualizado com sucesso.")
        return redirect("painel:locais_lista")
    return render(
        request,
        "painel/form_local.html",
        {
            "form": form,
            "local": local,
            "titulo_pagina": f"Editar Local — {local.nome}",
            "centro_lat": float(local.latitude),
            "centro_lng": float(local.longitude),
        },
    )


@equipe_administrativa_obrigatoria
@require_POST
def local_alternar_status(request, pk: int):
    local = get_object_or_404(LocalAtuacao, pk=pk)
    local.ativo = not local.ativo
    local.save(update_fields=["ativo", "atualizado_em"])
    estado = "ativado" if local.ativo else "desativado"
    messages.info(request, f"Local «{local.nome}» foi {estado}.")
    return redirect("painel:locais_lista")


# ==============================================================================
# Gestão de Agendas / Ações (com Alerta Solidário de Sobreposição em Tempo Real)
# ==============================================================================
@equipe_administrativa_obrigatoria
def agendas_lista(request):
    panorama = construir_panorama_territorial()
    sobrepostas_ids = panorama["agendas_sobrepostas_ids"]

    qs = AgendaAcao.objects.select_related("entidade", "local").order_by(
        "-ativa", "dia_semana", "horario_inicio", "local__nome"
    )
    entidade_id = (request.GET.get("entidade") or "").strip()
    local_id = (request.GET.get("local") or "").strip()
    busca = (request.GET.get("q") or "").strip()
    if entidade_id.isdigit():
        qs = qs.filter(entidade_id=int(entidade_id))
    if local_id.isdigit():
        qs = qs.filter(local_id=int(local_id))
    if busca:
        qs = qs.filter(
            Q(entidade__nome__icontains=busca)
            | Q(local__nome__icontains=busca)
            | Q(local__bairro__icontains=busca)
            | Q(itens_detalhe__icontains=busca)
        )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))
    for ag in page_obj:
        ag.em_sobreposicao = ag.id in sobrepostas_ids

    return render(
        request,
        "painel/agendas_lista.html",
        {
            "agendas": page_obj,
            "page_obj": page_obj,
            "busca": busca,
            "qs_filtros": _querystring_sem_page(request),
            "alertas_sobreposicao": panorama["alertas_sobreposicao"],
            "entidades": Entidade.objects.order_by("nome"),
            "locais": LocalAtuacao.objects.order_by("nome"),
            "filtros": request.GET,
        },
    )


HORARIO_PADRAO_TURNO = {
    AgendaAcao.Turno.MANHA: "08:00",
    AgendaAcao.Turno.TARDE: "14:00",
    AgendaAcao.Turno.NOITE: "19:30",
    AgendaAcao.Turno.MADRUGADA: "23:30",
}


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def agenda_criar(request):
    initial = {}
    if request.GET.get("local") and request.GET["local"].isdigit():
        initial["locais"] = [int(request.GET["local"])]
    if request.GET.get("entidade") and request.GET["entidade"].isdigit():
        initial["entidade"] = int(request.GET["entidade"])

    turno_get = (request.GET.get("turno") or "").strip()
    if turno_get in AgendaAcao.Turno.values:
        initial["turno"] = turno_get
        initial["horario_inicio"] = HORARIO_PADRAO_TURNO.get(turno_get, "19:30")

    freq_get = (request.GET.get("frequencia") or "").strip()
    if freq_get in AgendaAcao.Frequencia.values:
        initial["frequencia"] = freq_get

    dia_get = (request.GET.get("dia_semana") or "").strip()
    if dia_get.isdigit() and 0 <= int(dia_get) <= 6:
        initial["dia_semana"] = int(dia_get)

    data_get = (request.GET.get("data_especifica") or "").strip()
    if data_get:
        try:
            date.fromisoformat(data_get)
            initial["data_especifica"] = data_get
            if not freq_get:
                initial["frequencia"] = AgendaAcao.Frequencia.PONTUAL
        except ValueError:
            pass

    form = AgendaMultiLocalCreateForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        dados = form.cleaned_data
        entidade = dados["entidade"]
        locais = list(dados["locais"])
        criadas = []
        avisos_sobreposicao = []

        with transaction.atomic():
            for local in locais:
                nova = AgendaAcao(
                    entidade=entidade,
                    local=local,
                    frequencia=dados["frequencia"],
                    dia_semana=dados["dia_semana"],
                    data_especifica=dados["data_especifica"],
                    turno=dados["turno"],
                    horario_inicio=dados["horario_inicio"],
                    horario_fim=dados["horario_fim"],
                    tipo_alimentacao=dados["tipo_alimentacao"],
                    itens_detalhe=dados["itens_detalhe"],
                    refeicoes_estimadas=dados["refeicoes_estimadas"],
                    ativa=dados["ativa"],
                )
                nova.full_clean()
                nova.save()
                criadas.append(nova)

                if nova.ativa:
                    verif = verificar_sobreposicao_candidata(
                        entidade=entidade,
                        local=local,
                        frequencia=nova.frequencia,
                        turno=nova.turno,
                        dia_semana=nova.dia_semana,
                        data_especifica=nova.data_especifica,
                        ignorar_agenda_id=nova.pk,
                    )
                    if verif.possui_alerta_outra_entidade:
                        nomes_conflito = ", ".join(
                            sorted(
                                {
                                    ag.entidade.nome
                                    for ag in verif.conflitos_outras_entidades
                                }
                            )
                        )
                        avisos_sobreposicao.append(
                            f"{local.nome} (já atendido neste turno por: {nomes_conflito})"
                        )

        messages.success(
            request,
            f"{len(criadas)} agendamento(s) registrado(s) com sucesso para «{entidade.nome}».",
        )
        if avisos_sobreposicao:
            messages.warning(
                request,
                "Alerta de Sobreposição Solidária (cadastro mantido normalmente): "
                + "; ".join(avisos_sobreposicao)
                + ". Sugerimos diálogo entre as coordenações para evitar excesso no mesmo horário.",
            )
        return redirect("painel:agendas_lista")

    return render(
        request,
        "painel/form_agenda_criar.html",
        {"form": form, "titulo_pagina": "Agendar Nova Ação (Um ou Mais Locais)"},
    )


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def agenda_editar(request, pk: int):
    agenda = get_object_or_404(AgendaAcao, pk=pk)
    form = AgendaEdicaoForm(request.POST or None, instance=agenda)
    if request.method == "POST" and form.is_valid():
        agenda = form.save()
        messages.success(request, f"Agenda em «{agenda.local.nome}» atualizada.")
        if agenda.ativa:
            verif = verificar_sobreposicao_candidata(
                entidade=agenda.entidade,
                local=agenda.local,
                frequencia=agenda.frequencia,
                turno=agenda.turno,
                dia_semana=agenda.dia_semana,
                data_especifica=agenda.data_especifica,
                ignorar_agenda_id=agenda.pk,
            )
            if verif.possui_alerta_outra_entidade:
                nomes_conflito = ", ".join(
                    sorted(
                        {ag.entidade.nome for ag in verif.conflitos_outras_entidades}
                    )
                )
                messages.warning(
                    request,
                    f"Atenção: Permanece uma sobreposição em «{agenda.local.nome}» "
                    f"neste turno com: {nomes_conflito}.",
                )
        return redirect("painel:agendas_lista")

    return render(
        request,
        "painel/form_agenda_editar.html",
        {
            "form": form,
            "agenda": agenda,
            "titulo_pagina": f"Editar Agenda — {agenda.entidade.nome}",
        },
    )


@equipe_administrativa_obrigatoria
@require_POST
def agenda_alternar_status(request, pk: int):
    agenda = get_object_or_404(AgendaAcao, pk=pk)
    agenda.ativa = not agenda.ativa
    agenda.save(update_fields=["ativa", "atualizado_em"])
    estado = "reativada" if agenda.ativa else "pausada"
    messages.info(request, f"Agenda em «{agenda.local.nome}» foi {estado}.")
    return redirect("painel:agendas_lista")


@equipe_administrativa_obrigatoria
@require_POST
def agenda_excluir(request, pk: int):
    agenda = get_object_or_404(AgendaAcao, pk=pk)
    resumo = str(agenda)
    agenda.delete()
    messages.success(request, f"Agenda removida: {resumo}.")
    return redirect("painel:agendas_lista")


@equipe_administrativa_obrigatoria
@require_http_methods(["GET", "POST"])
def verificar_sobreposicao_htmx(request):
    """
    Endpoint HTMX para pré-visualização em tempo real de alertas de sobreposição
    enquanto o administrador preenche o formulário de criação ou edição de agenda.
    """
    dados = request.POST if request.method == "POST" else request.GET

    entidade_id = (dados.get("entidade") or "").strip()
    entidade = (
        Entidade.objects.filter(pk=int(entidade_id)).first()
        if entidade_id.isdigit()
        else None
    )

    local_ids_raw = dados.getlist("locais") or (
        [dados.get("local")] if dados.get("local") else []
    )
    local_ids = [int(lid) for lid in local_ids_raw if lid and str(lid).isdigit()]
    locais = list(LocalAtuacao.objects.filter(pk__in=local_ids).order_by("nome"))

    frequencia = (dados.get("frequencia") or AgendaAcao.Frequencia.SEMANAL).strip()
    turno = (dados.get("turno") or "").strip()
    dia_str = (dados.get("dia_semana") or "").strip()
    data_str = (dados.get("data_especifica") or "").strip()
    ignorar_str = (dados.get("ignorar_agenda_id") or "").strip()

    dia_semana = int(dia_str) if dia_str.isdigit() else None
    ignorar_id = int(ignorar_str) if ignorar_str.isdigit() else None
    data_especifica = None
    if data_str:
        try:
            data_especifica = date.fromisoformat(data_str)
        except ValueError:
            data_especifica = None

    janela_completa = bool(
        locais
        and turno
        and (
            (frequencia == AgendaAcao.Frequencia.SEMANAL and dia_semana is not None)
            or (
                frequencia == AgendaAcao.Frequencia.PONTUAL
                and data_especifica is not None
            )
        )
    )

    resultados = []
    possui_alerta_outra = False
    possui_duplicidade_mesma = False

    if janela_completa:
        for loc in locais:
            res = verificar_sobreposicao_candidata(
                entidade=entidade,
                local=loc,
                frequencia=frequencia,
                turno=turno,
                dia_semana=dia_semana,
                data_especifica=data_especifica,
                ignorar_agenda_id=ignorar_id,
            )
            if res.possui_alerta_outra_entidade:
                possui_alerta_outra = True
            if res.duplicidades_mesma_entidade:
                possui_duplicidade_mesma = True
            resultados.append(res)

    return render(
        request,
        "painel/partials/alerta_sobreposicao_form.html",
        {
            "janela_completa": janela_completa,
            "resultados": resultados,
            "possui_alerta_outra": possui_alerta_outra,
            "possui_duplicidade_mesma": possui_duplicidade_mesma,
            "total_locais_selecionados": len(locais),
        },
    )


@equipe_administrativa_obrigatoria
def calendario_planejamento(request):
    """Calendário semanal de planejamento para identificar lacunas e pré-preencher agendamentos."""
    calendario = montar_calendario_semanal(
        semana_str=request.GET.get("semana"),
        filtros=request.GET,
    )
    local_id = (request.GET.get("local") or "").strip()
    local_selecionado = (
        LocalAtuacao.objects.filter(pk=int(local_id)).first()
        if local_id.isdigit()
        else None
    )

    pares_sem_semana = [
        (k, v) for k, v in request.GET.items() if k != "semana" and str(v).strip()
    ]
    qs_sem_semana = urlencode(pares_sem_semana)

    return render(
        request,
        "painel/calendario_planejamento.html",
        {
            "calendario": calendario,
            "local_selecionado": local_selecionado,
            "qs_sem_semana": qs_sem_semana,
            "locais": LocalAtuacao.objects.filter(ativo=True).order_by("nome"),
            "entidades": Entidade.objects.filter(ativa=True).order_by("nome"),
            "regioes": LocalAtuacao.Regiao.choices,
            "filtros": request.GET,
        },
    )
