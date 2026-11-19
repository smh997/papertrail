import secrets
from typing import Annotated

from fastapi import HTTPException, Depends
from app.config import settings
from fastapi.security import APIKeyHeader

KEYS = settings.api_keys

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)

def get_user_id(api_key: Annotated[str | None, Depends(api_key_header)]) -> str:
    if api_key:
        for known_key, user_id in KEYS.items():
            if secrets.compare_digest(api_key.encode(), known_key.encode()):
                return user_id
    raise HTTPException(status_code=401, detail="Invalid or missing API key")