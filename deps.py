from typing import Annotated

from fastapi import Depends , HTTPException
from fastapi.security import OAuth2PasswordBearer

from app.db import DbSession
from app.models import User
from app.security import decode_access_token

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login") # it reads the token

async def get_current_user(token : Annotated[str, Depends(oauth2_scheme)], db: DbSession) -> User:
    unauthorized = HTTPException(
        status_code=401,
        detail = "Could not validate credentials",
        headers={"WWW-Authenticate":"Bearer"},

    )
    user_id = decode_access_token(token)
    if user_id is None:
        raise unauthorized
    user = await db.get(User , user_id)
    if user is None or not user.is_active:
        raise unauthorized
    return user

CurrentUser = Annotated[User , Depends(get_current_user)]