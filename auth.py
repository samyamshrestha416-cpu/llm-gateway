import asyncio
from typing	import	Annotated
from fastapi	import	APIRouter,	Depends,	HTTPException
from fastapi.security	import	OAuth2PasswordRequestForm
from sqlalchemy	import	select
from sqlalchemy.exc	import	IntegrityError
from app.db	import	DbSession
from app.models	import	User
from app.schemas	import	Token,	UserCreate,	UserOut
from app.security	import	create_access_token,	hash_password,	verify_password

router = APIRouter(prefix="/auth" , tags=["auth"])

@router.post("/signup" , response_model=UserOut , status_code=201)
async def signup(data: UserCreate, db:DbSession):
    email = data.email.lower()
    existing = await db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=409 , detail= "Email already registered")

    hashed = await asyncio.to_thread(hash_password, data.password)
    user = User(email = email ,hashed_password = hashed)
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status_code=409 , detail = "Email already registered")
    await db.refresh(user)
    return user

@router.post("/login", response_model=Token)
async def login(form: Annotated[OAuth2PasswordRequestForm,Depends()], db : DbSession):
    user = await db.scalar(select(User).where(User.email == form.username.lower()))# form.username.lower vaneko nai login garne bela magne email ho
    valid = user is not None and await asyncio.to_thread(
        verify_password , form.password , user.hashed_password
    )
    if not valid:
        raise HTTPException(
            status_code = 401,
            detail = "Incorrect email or password",
            headers={"WWW.Authenticate":"Bearer"},
        )
    return Token(access_token=create_access_token(user.id))