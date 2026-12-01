"""
Gerador de feeds iCalendar (RFC 5545) e mensagens formatadas para WhatsApp
para as ações da Conexão Comunitária (Feira de Santana - BA).

Respeita integralmente a LGPD: exporta apenas dados institucionais públicos
(entidade, local público, horário e tipo de alimentação).
"""

from datetime import date, datetime, timedelta
from typing import Iterable
from urllib.parse import quote

from django.utils import timezone

from rede.models import AgendaAcao

BYDAY_MAP = {
    0: "MO",
    1: "TU",
    2: "WE",
    3: "TH",
    4: "FR",
    5: "SA",
    6: "SU",
}


def escapar_texto_ical(valor: str) -> str:
    """Escapa caracteres especiais exigidos pela especificação RFC 5545."""
    if not valor:
        return ""
    return (
        str(valor)
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


def gerar_conteudo_ical(
    agendas: Iterable[AgendaAcao],
    nome_calendario: str = "Conexão Comunitária — Feira de Santana",
    hoje: date | None = None,
    base_url: str = "https://ccomunitaria.gabrielcjr.website",
) -> str:
    """Gera o conteúdo completo de um arquivo .ics válido (RFC 5545)."""
    ref = hoje or timezone.localdate()
    dtstamp = timezone.now().strftime("%Y%m%dT%H%M%SZ")

    linhas = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Conexao Comunitaria//Feira de Santana//PT-BR",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escapar_texto_ical(nome_calendario)}",
        "X-WR-TIMEZONE:America/Sao_Paulo",
    ]

    for ag in agendas:
        if ag.frequencia == AgendaAcao.Frequencia.PONTUAL and ag.data_especifica:
            data_base = ag.data_especifica
        else:
            dia_alvo = ag.dia_semana if ag.dia_semana is not None else 0
            dias_ate = (dia_alvo - ref.weekday()) % 7
            data_base = ref + timedelta(days=dias_ate)

        dt_inicio = datetime.combine(data_base, ag.horario_inicio)
        if ag.horario_fim:
            data_fim = data_base + (
                timedelta(days=1)
                if ag.horario_fim <= ag.horario_inicio
                else timedelta(0)
            )
            dt_fim = datetime.combine(data_fim, ag.horario_fim)
        else:
            dt_fim = dt_inicio + timedelta(hours=1)

        resumo = (
            f"{ag.entidade.sigla or ag.entidade.nome} — "
            f"{ag.get_tipo_alimentacao_display()} ({ag.local.nome})"
        )
        localizacao = f"{ag.local.nome}, {ag.local.bairro}, Feira de Santana - BA"

        desc_partes = [
            f"Entidade: {ag.entidade.nome}",
            f"Local: {ag.local.nome} ({ag.local.get_tipo_display()})",
            f"Turno: {ag.get_turno_display()}",
            f"Alimentação: {ag.get_tipo_alimentacao_display()} (~{ag.refeicoes_estimadas} porções)",
        ]
        if ag.itens_detalhe:
            desc_partes.append(f"Detalhes: {ag.itens_detalhe}")
        desc_partes.append(f"Mais informações: {base_url}/locais/{ag.local.slug}/")
        descricao = "\n".join(desc_partes)

        linhas.extend(
            [
                "BEGIN:VEVENT",
                f"UID:agenda-{ag.id}@ccomunitaria.gabrielcjr.website",
                f"DTSTAMP:{dtstamp}",
                f"DTSTART;TZID=America/Sao_Paulo:{dt_inicio.strftime('%Y%m%dT%H%M%S')}",
                f"DTEND;TZID=America/Sao_Paulo:{dt_fim.strftime('%Y%m%dT%H%M%S')}",
            ]
        )
        if ag.frequencia == AgendaAcao.Frequencia.SEMANAL and ag.dia_semana is not None:
            linhas.append(f"RRULE:FREQ=WEEKLY;BYDAY={BYDAY_MAP[ag.dia_semana]}")

        linhas.extend(
            [
                f"SUMMARY:{escapar_texto_ical(resumo)}",
                f"LOCATION:{escapar_texto_ical(localizacao)}",
                f"DESCRIPTION:{escapar_texto_ical(descricao)}",
                f"URL:{base_url}/locais/{ag.local.slug}/",
                "END:VEVENT",
            ]
        )

    linhas.append("END:VCALENDAR")
    return "\r\n".join(linhas) + "\r\n"


def gerar_texto_whatsapp_acao(
    ag: AgendaAcao,
    base_url: str = "https://ccomunitaria.gabrielcjr.website",
) -> str:
    """Monta texto pronto para compartilhamento de uma ação no WhatsApp."""
    texto = (
        f"*Conexão Comunitária · Feira de Santana*\n"
        f"{ag.resumo_quando}, {ag.resumo_horario} ({ag.get_turno_display()})\n"
        f"*{ag.entidade.nome}* — {ag.get_tipo_alimentacao_display()}\n"
        f"Local: {ag.local.nome} ({ag.local.bairro})\n"
        f"Veja a grade completa: {base_url}/locais/{ag.local.slug}/"
    )
    return f"https://wa.me/?text={quote(texto)}"


def gerar_url_whatsapp_semana(
    resumo_titulo: str,
    total_acoes: int,
    url_completa: str,
) -> str:
    """Monta link de compartilhamento da semana ou página no WhatsApp."""
    texto = (
        f"*Conexão Comunitária · Feira de Santana*\n"
        f"{resumo_titulo} ({total_acoes} ações cadastradas).\n"
        f"Confira locais e turnos livres: {url_completa}"
    )
    return f"https://wa.me/?text={quote(texto)}"
