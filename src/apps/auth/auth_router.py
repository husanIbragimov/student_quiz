from fastapi import APIRouter, Depends, status

from src.apps.auth.dependencies import AuthServiceDep
from src.apps.auth.schemas import (
    EmailIn,
    GoogleLoginIn,
    LoginIn,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    TokenIn,
    TokenPair,
    UserOut,
)
from src.common.rate_limit import RateLimit

router = APIRouter(
    prefix="/auth", tags=["auth"], dependencies=[Depends(RateLimit(times=10, seconds=60))]
)


@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(data: RegisterIn, service: AuthServiceDep) -> UserOut:
    return await service.register(data)


@router.post("/login")
async def login(data: LoginIn, service: AuthServiceDep) -> TokenPair:
    return await service.login(data.email, data.password)


@router.post("/google")
async def login_with_google(data: GoogleLoginIn, service: AuthServiceDep) -> TokenPair:
    return await service.login_with_google(data.id_token)


@router.post("/refresh")
async def refresh(data: RefreshIn, service: AuthServiceDep) -> TokenPair:
    return await service.refresh(data.refresh_token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(data: RefreshIn, service: AuthServiceDep) -> None:
    await service.logout(data.refresh_token)


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT)
async def verify_email(data: TokenIn, service: AuthServiceDep) -> None:
    await service.verify_email(data.token)


@router.post("/resend-verification", status_code=status.HTTP_204_NO_CONTENT)
async def resend_verification(data: EmailIn, service: AuthServiceDep) -> None:
    await service.resend_verification(data.email)


@router.post("/forgot-password", status_code=status.HTTP_204_NO_CONTENT)
async def forgot_password(data: EmailIn, service: AuthServiceDep) -> None:
    await service.forgot_password(data.email)


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
async def reset_password(data: ResetPasswordIn, service: AuthServiceDep) -> None:
    await service.reset_password(data.token, data.new_password)
