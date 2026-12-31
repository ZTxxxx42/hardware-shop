"""认证用例:注册、登录、微信静默登录、主动退出（令牌撤销）。"""
from __future__ import annotations

import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.exceptions import BusinessError, NotFoundError
from app.core.logging import audit_log
from app.core.security import AuthUser, create_access_token, hash_password, verify_password
from app.models import User  # 由 database agent 提供
from app.schemas.auth import (
    LoginRequest,
    LogoutResponse,
    RegisterRequest,
    TokenResponse,
    UserBrief,
    WeChatLoginRequest,
)
from app.services.wechat import WeChatMpClient


def _level_code(user: User) -> str | None:
    return getattr(getattr(user, "profile", None), "level_code", None)


def _assert_user_can_login(user: User) -> None:
    if not user.is_active or user.deletion_status == "PENDING":
        raise BusinessError(
            "账号已停用或正在注销中，无法登录",
            code="ACCOUNT_DISABLED",
            status_code=403,
        )


def _issue_token(user: User) -> TokenResponse:
    level_code = _level_code(user)
    token = create_access_token(
        user.id,
        user.role,
        level_code,
        token_version=user.token_version,
    )
    return TokenResponse(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserBrief(
            id=user.id,
            username=user.username,
            role=user.role,
            phone=getattr(user, "phone", None),
            level_code=level_code,
        ),
    )


def register(db: Session, payload: RegisterRequest) -> TokenResponse:
    exists = db.scalars(select(User).where(User.username == payload.username)).first()
    if exists is not None:
        raise BusinessError("用户名已存在")

    try:
        password_hash = hash_password(payload.password)
    except ValueError as exc:
        raise BusinessError(str(exc)) from exc

    user = User(
        username=payload.username,
        password_hash=password_hash,
        role="member",
        phone=payload.phone,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise BusinessError("用户名已存在") from exc
    db.refresh(user)
    audit_log("auth.register", user_id=user.id, username=user.username)
    # 会员等级由后台指定(架构设计.md 7.1「固定 3 级、后台人工指定」),
    # 注册时不创建 member_profile,level_code 为空 → 价格回退零售价,符合 3.2。
    return _issue_token(user)


def login(db: Session, payload: LoginRequest) -> TokenResponse:
    user = db.scalars(
        select(User).options(joinedload(User.profile)).where(User.username == payload.username)
    ).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        audit_log("auth.login_failed", username=payload.username)
        raise BusinessError("用户名或密码错误")
    _assert_user_can_login(user)
    audit_log("auth.login", user_id=user.id, role=user.role)
    return _issue_token(user)


def wechat_login(
    db: Session,
    payload: WeChatLoginRequest,
    client: WeChatMpClient | None = None,
) -> TokenResponse:
    session = (client or WeChatMpClient()).jscode2session(payload.code)
    user = db.scalars(
        select(User).options(joinedload(User.profile)).where(User.openid == session.openid)
    ).first()
    if user is None:
        user = User(
            username=f"wx_{secrets.token_urlsafe(18)}",
            password_hash=hash_password(secrets.token_urlsafe(48)),
            role="member",
            openid=session.openid,
            unionid=session.unionid,
        )
        db.add(user)
        try:
            db.commit()
            db.refresh(user)
        except IntegrityError:
            # 并发首次微信登录碰撞 uq_user_openid，回滚后回读已建账号
            db.rollback()
            user = db.scalars(
                select(User).options(joinedload(User.profile)).where(User.openid == session.openid)
            ).first()
            if user is None:
                raise
    elif session.unionid and user.unionid != session.unionid:
        user.unionid = session.unionid
        db.commit()

    _assert_user_can_login(user)
    audit_log("auth.wechat_login", user_id=user.id)
    return _issue_token(user)


def logout(db: Session, user: AuthUser) -> LogoutResponse:
    """递增 token_version，使当前用户此前签发的全部 JWT 立即失效。"""
    user_row = db.get(User, user.id)
    if user_row is None:
        raise NotFoundError("用户不存在")
    user_row.token_version += 1
    db.commit()
    audit_log("auth.logout", user_id=user.id, token_version=user_row.token_version)
    return LogoutResponse(detail="已退出登录")
