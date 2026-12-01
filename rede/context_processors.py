"""Context processor leve para indicadores globais, frescor e URL de tiles do mapa."""

from urllib.parse import quote

from django.conf import settings

from rede.models import Entidade, LocalAtuacao
from rede.services import obter_ultima_atualizacao_rede

CARTO_VOYAGER_BASE = (
    "https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png"
)


def obter_carto_tile_url() -> str:
    chave = getattr(settings, "CARTO_API_KEY", "").strip()
    if chave:
        return f"{CARTO_VOYAGER_BASE}?key={quote(chave)}"
    return CARTO_VOYAGER_BASE


def estatisticas_globais(request):
    """Disponibiliza contadores básicos, frescor da rede e URL de tiles CARTO."""
    tile_url = obter_carto_tile_url()
    try:
        return {
            "nav_total_entidades": Entidade.objects.filter(ativa=True).count(),
            "nav_total_locais": LocalAtuacao.objects.filter(ativo=True).count(),
            "carto_tile_url": tile_url,
            "ultima_atualizacao_rede": obter_ultima_atualizacao_rede(),
        }
    except Exception:
        return {
            "nav_total_entidades": 0,
            "nav_total_locais": 0,
            "carto_tile_url": tile_url,
            "ultima_atualizacao_rede": None,
        }
