"""Signed bearer-token authentication helpers for the ALAAS API."""
from functools import wraps
from flask import current_app, g, jsonify, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

TOKEN_SALT = "alaas-api-access-v1"

def _serializer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt=TOKEN_SALT)

def issue_access_token(*, subject, role, **claims):
    """Create a signed token. The caller must supply a stable subject and role."""
    return _serializer().dumps({"sub": str(subject), "role": role, **claims})

def require_roles(*allowed_roles):
    """Require a valid, unexpired bearer token with one of the allowed roles."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            header = request.headers.get("Authorization", "")
            scheme, _, token = header.partition(" ")
            if scheme.lower() != "bearer" or not token.strip():
                return jsonify({"error": "Authentication required"}), 401
            try:
                principal = _serializer().loads(
                    token.strip(),
                    max_age=int(current_app.config.get("ACCESS_TOKEN_TTL_SECONDS", 3600)),
                )
            except SignatureExpired:
                return jsonify({"error": "Access token expired"}), 401
            except BadSignature:
                return jsonify({"error": "Invalid access token"}), 401
            if not isinstance(principal, dict) or not principal.get("sub") or not principal.get("role"):
                return jsonify({"error": "Invalid access token"}), 401
            if principal["role"] not in allowed_roles:
                return jsonify({"error": "Insufficient permissions"}), 403
            g.current_principal = principal
            return view(*args, **kwargs)
        return wrapped
    return decorator
