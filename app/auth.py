"""Credential determines BOTH company and role, never the body."""
from dataclasses import dataclass
from hmac import compare_digest
from fastapi import HTTPException
from app.config import IDENTITIES, Settings

@dataclass(frozen=True)
class Identity:
    company: str
    role: str


def authenticate(authorization: str | None, settings: Settings) -> Identity:
    if authorization:
        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == "bearer":
            for name, expected in settings.tokens.items():
                if compare_digest(parts[1].encode(), expected.encode()):
                    return Identity(*IDENTITIES[name])
    raise HTTPException(401, detail="unauthorized", headers={"WWW-Authenticate": "Bearer"})


def authorize(identity: Identity, *roles: str) -> Identity:
    if identity.role not in roles:
        raise HTTPException(403, detail="forbidden")
    return identity
