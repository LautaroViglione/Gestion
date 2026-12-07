import base64
import hashlib
import hmac
import json
import os
from fastapi import Request, Response

SECRET_KEY = os.getenv("SESSION_SECRET", "dev-secret-gestion-cursos-2026").encode("utf-8")
COOKIE_NAME = "gestion_session"


def _firmar(payload_b64: str) -> str:
    return hmac.new(SECRET_KEY, payload_b64.encode("utf-8"), hashlib.sha256).hexdigest()


def crear_cookie_sesion(response: Response, data: dict) -> None:
    """Serializa y firma la sesión en una cookie HttpOnly reutilizable por rol."""
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    payload_b64 = base64.urlsafe_b64encode(raw).decode("utf-8")
    firma = _firmar(payload_b64)
    response.set_cookie(
        key=COOKIE_NAME,
        value=f"{payload_b64}.{firma}",
        httponly=True,
        samesite="lax",
    )


def leer_sesion(request: Request) -> dict | None:
    """Verifica la firma HMAC de la cookie y devuelve el dict de sesión o None."""
    token = request.cookies.get(COOKIE_NAME)
    if not token or "." not in token:
        return None
    payload_b64, firma = token.rsplit(".", 1)
    if not hmac.compare_digest(_firmar(payload_b64), firma):
        return None
    try:
        raw = base64.urlsafe_b64decode(payload_b64.encode("utf-8"))
        return json.loads(raw.decode("utf-8"))
    except Exception:
        return None


def limpiar_sesion(response: Response) -> None:
    response.delete_cookie(key=COOKIE_NAME)
