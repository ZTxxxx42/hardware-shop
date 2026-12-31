"""应用配置(pydantic-settings)。环境变量经 .env 注入。"""
from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "五金商贸 API"
    debug: bool = False
    api_prefix: str = "/api"
    log_level: str = "INFO"

    secret_key: str = "change-me"
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = 60 * 24

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/hardware_shop"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    db_pool_recycle: int = 1800
    db_pool_timeout: int = 15
    db_connect_timeout: int = 5
    db_statement_timeout_ms: int = 15000

    # 生产环境由 Nginx 统一压缩，默认关闭后端重复 GZip；本地直连可设为 true
    enable_gzip: bool = False

    # 前端开发服务白名单,JSON 数组格式
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://127.0.0.1:5173",
        "http://127.0.0.1:5174",
        "http://127.0.0.1:5175",
    ]

    # 微信小程序静默登录；空配置时接口失败关闭。
    wechat_mp_appid: str = ""
    wechat_mp_appsecret: str = ""
    wechat_mp_jscode2session_url: str = "https://api.weixin.qq.com/sns/jscode2session"
    wechat_mp_timeout_seconds: float = 5.0

    # 订单超时未支付自动取消并回补预占库存（分钟）
    order_unpaid_expire_minutes: int = 30

    # 商品图片上传本地存储目录（生产通过 Docker Volume 与 Nginx 共享，后续可替换为 OSS/COS）
    upload_dir: str = "uploads"
    upload_max_size_bytes: int = 5 * 1024 * 1024

    # 种子脚本显式允许演示弱口令开关（仅开发/演示环境开启）
    allow_demo_seed: bool = False

    # 支付网关占位(MVP 联调时替换为真实商户配置)
    wechat_pay_api_v3_key: str = ""
    alipay_app_private_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
