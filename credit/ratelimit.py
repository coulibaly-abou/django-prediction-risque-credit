"""Limitation du nombre de requêtes par adresse IP (fenêtre fixe, stockée dans le cache Django).

Les limites sont définies dans `settings.RATE_LIMITS` : {portée: (nombre_max, durée_en_secondes)}.
"""

import time
from collections.abc import Callable
from functools import wraps

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest, HttpResponse


def client_ip(request: HttpRequest) -> str:
    """Adresse IP du client.

    Derrière un proxy (hébergeur), REMOTE_ADDR est celle du proxy : on lit alors
    X-Forwarded-For en partant de la DROITE (valeur ajoutée par le proxy de confiance),
    car le début de l'en-tête peut être falsifié par le client.
    """
    trusted_proxies = getattr(settings, "RATE_LIMIT_TRUSTED_PROXIES", 0)
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
    if trusted_proxies and len(hops) >= trusted_proxies:
        return hops[-trusted_proxies]
    return request.META.get("REMOTE_ADDR", "inconnue")


def is_rate_limited(request: HttpRequest, scope: str) -> tuple[bool, int]:
    """Compte la requête ; renvoie (limite dépassée ?, secondes avant la prochaine fenêtre)."""
    max_requests, window = settings.RATE_LIMITS[scope]
    now = int(time.time())
    window_start = now - now % window
    key = f"rl:{scope}:{client_ip(request)}:{window_start}"
    cache.add(key, 0, timeout=window)
    try:
        count = cache.incr(key)
    except ValueError:  # clé expirée entre add et incr
        cache.set(key, 1, timeout=window)
        count = 1
    retry_after = window_start + window - now
    return count > max_requests, max(retry_after, 1)


def rate_limit(scope: str, on_limited: Callable[[HttpRequest, int], HttpResponse]):
    """Décorateur : limite les requêtes POST d'une vue."""

    def decorator(view):
        @wraps(view)
        def wrapper(request: HttpRequest, *args, **kwargs) -> HttpResponse:
            if request.method == "POST":
                limited, retry_after = is_rate_limited(request, scope)
                if limited:
                    response = on_limited(request, retry_after)
                    response["Retry-After"] = str(retry_after)
                    return response
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
