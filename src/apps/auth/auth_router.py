from fastapi import APIRouter, Depends, status

from src.apps.auth.dependencies import AuthServiceDep
from src.apps.auth.schemas import (
    EmailIn,
    GoogleLoginIn,
    LoginIn,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    TelegramLoginIn,
    TokenIn,
    TokenPair,
    UserOut,
)
from src.common.rate_limit import RateLimit

router = APIRouter(prefix="/auth", tags=["auth"])
strict = APIRouter(dependencies=[Depends(RateLimit(times=10, seconds=60))])
# Every start of the app calls these, and a mobile network hides many users behind one IP.
relaxed = APIRouter(dependencies=[Depends(RateLimit(times=600, seconds=60))])


@strict.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: RegisterIn, service: AuthServiceDep) -> UserOut:
    return await service.register(data)


@strict.post("/login")
async def login(data: LoginIn, service: AuthServiceDep) -> TokenPair:
    return await service.login(data.email, data.password)


@strict.post("/google")
async def login_with_google(data: GoogleLoginIn, service: AuthServiceDep) -> TokenPair:
    return await service.login_with_google(data.id_token)


@relaxed.post("/telegram")
async def login_with_telegram(data: TelegramLoginIn, service: AuthServiceDep) -> TokenPair:
    return await service.login_with_telegram(data.init_data)


@relaxed.post("/refresh")
async def refresh(data: RefreshIn, service: AuthServiceDep) -> TokenPair:
    return await service.refresh(data.refresh_token)


@strict.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshIn, service: AuthServiceDep) -> None:
    await service.logout(data.refresh_token)


@strict.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT)
async def verify_email(data: TokenIn, service: AuthServiceDep) -> None:
    await service.verify_email(data.token)


@strict.post("/resend-verification", status_code=status.HTTP_204_NO_CONTENT)
async def resend_verification(data: EmailIn, service: AuthServiceDep) -> None:
    await service.resend_verification(data.email)


@strict.post("/forgot-password", status_code=status.HTTP_204_NO_CONTENT)
async def forgot_password(data: EmailIn, service: AuthServiceDep) -> None:
    await service.forgot_password(data.email)


@strict.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(data: ResetPasswordIn, service: AuthServiceDep) -> None:
    await service.reset_password(data.token, data.new_password)


router.include_router(strict)
router.include_router(relaxed)
