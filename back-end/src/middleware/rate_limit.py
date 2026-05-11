"""Rate limiter usando slowapi.

Limites por IP do cliente (header X-Forwarded-For respeitado se vier de proxy).
Limites lidos das Settings — trocar valor = trocar env var, sem deploy.
"""
from slowapi import Limiter
from slowapi.util import get_remote_address

from src.core.settings import get_settings

_settings = get_settings()

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],  # sem limite global; cada rota declara o seu
)

CHAT_LIMIT = f"{_settings.rate_limit_chat_per_minute}/minute"
UPLOAD_LIMIT = f"{_settings.rate_limit_upload_per_minute}/minute"
