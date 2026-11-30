from datetime import datetime , timedelta,timezone
import jwt
from pwdlib import PasswordHash
from app.config import settings

password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"

def hash_password(plain : str) -> str:
    return password_hash.hash(plain)

def verify_password(plain:str , hashed:str ) -> bool:
    return password_hash.verify(plain , hashed)

def create_access_token(user_id: int , minutes:int | None = None) -> str:
    lifetime = minutes if minutes is not None else settings.access_token_minutes
    expire = datetime.now(timezone.utc)+timedelta(minutes=lifetime)
    payload = {"sub": str(user_id) , "exp":expire}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)

def decode_access_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token ,settings.secret_key ,algorithms=[ALGORITHM])
        return int(payload["sub"])
    except (jwt.InvalidTokenError , KeyError ,ValueError):
        return None
