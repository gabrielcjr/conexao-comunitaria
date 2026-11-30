"""Context processor leve para indicadores globais no cabeçalho/rodapé."""

from rede.models import Entidade, LocalAtuacao


def estatisticas_globais(request):
    """Disponibiliza contadores básicos sem sobrecarregar páginas administrativas."""
    try:
        return {
            "nav_total_entidades": Entidade.objects.filter(ativa=True).count(),
            "nav_total_locais": LocalAtuacao.objects.filter(ativo=True).count(),
        }
    except Exception:
        return {
            "nav_total_entidades": 0,
            "nav_total_locais": 0,
        }
