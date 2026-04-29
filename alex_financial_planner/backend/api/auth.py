"""
Clerk JWT authentication middleware.
Validates Bearer tokens from the Clerk auth provider using JWKS.
"""
import os
import logging
from functools import lru_cache

import httpx
import jwt
from fastapi import Depends, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger(__name__)
bearer_scheme = HTTPBearer(auto_error=False)


@lru_cache(maxsize=1)
def _get_jwks() -> dict:
    """Fetch and cache the JWKS from Clerk."""
    jwks_url = os.environ["CLERK_JWKS_URL"]
    with httpx.Client(timeout=10) as client:
        response = client.get(jwks_url)
        response.raise_for_status()
        return response.json()


def _get_public_key(kid: str):
    """Find the matching public key from the JWKS for the token's kid."""
    from jwt.algorithms import RSAAlgorithm
    jwks = _get_jwks()
    for key_data in jwks.get("keys", []):
        if key_data.get("kid") == kid:
            return RSAAlgorithm.from_jwk(key_data)
    return None


def verify_token(token: str) -> dict:
    """
    Verify a Clerk JWT token and return the payload.
    Raises HTTPException on any auth failure.
    """
    try:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        if not kid:
            raise HTTPException(status_code=401, detail="Token missing kid header")

        public_key = _get_public_key(kid)
        if not public_key:
            # Refresh cache on key miss (key rotation)
            _get_jwks.cache_clear()
            public_key = _get_public_key(kid)
        if not public_key:
            raise HTTPException(status_code=401, detail="Public key not found for kid")

        issuer = os.environ.get("CLERK_ISSUER", "")
        algorithms = ["RS256"]

        payload = jwt.decode(
            token,
            public_key,
            algorithms=algorithms,
            issuer=issuer if issuer else None,
            options={"verify_iss": bool(issuer)},
        )
        return payload

    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token expired")
    except jwt.InvalidTokenError as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")


async def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
) -> str:
    """FastAPI dependency: extract and validate the Clerk user ID from Bearer token."""
    if credentials is None:
        raise HTTPException(status_code=401, detail="No authorization header")
    payload = verify_token(credentials.credentials)
    user_id = payload.get("sub")
    if not user_id:
        raise HTTPException(status_code=401, detail="Token missing sub claim")
    return user_id
