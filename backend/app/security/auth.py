"""Admin authentication guard for ingestion and administrative routes."""

import hmac
from fastapi import HTTPException, Request, status


def require_admin_key(request: Request) -> None:
    """Protect ingestion/validation endpoints from unauthorized public access.

    - In staging/production: fails closed (HTTP 403) unless SYNTERRA_ADMIN_API_KEY
      is configured and matches the X-Admin-Key request header in constant time.
    - In development/test: allows local requests when admin_api_key is unset;
      enforces matching X-Admin-Key whenever admin_api_key is configured.
    """
    settings = request.app.state.settings
    configured_key = (settings.admin_api_key or "").strip()

    if settings.env in {"staging", "production"}:
        if not configured_key:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Administrative ingestion endpoints are disabled on this public deployment.",
            )
        provided = (request.headers.get("X-Admin-Key") or "").strip()
        if not provided or not hmac.compare_digest(provided, configured_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Valid administrative credential required.",
            )
        return

    if configured_key:
        provided = (request.headers.get("X-Admin-Key") or "").strip()
        if not provided or not hmac.compare_digest(provided, configured_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Valid administrative credential required.",
            )
