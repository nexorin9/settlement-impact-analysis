"""配置面：唯一读取环境变量的地方。

所有外部对接凭据（HRP 只读视图 / 协作平台 / 模型端点）一律从环境变量读，
缺失即报缺配置错误，不静默使用默认值或不存在的账号。只给键名与默认值的是
.env.example，不在代码里写任何真实凭据。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


class MissingConfigError(ValueError):
    """缺少必需的环境变量配置。"""

    def __init__(self, names: tuple[str, ...]):
        self.names = names
        super().__init__("缺少必需配置：" + "、".join(names) + "（见 .env.example）")


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)


@dataclass(frozen=True)
class HrpConfig:
    """HRP 只读视图配置（凭据全来自环境变量，无默认账号）。"""

    host: str = ""
    port: str = "5432"
    user: str = ""
    password: str = ""
    database: str = ""

    @classmethod
    def from_env(cls) -> "HrpConfig":
        return cls(
            host=env("HRP_DB_HOST"),
            port=env("HRP_DB_PORT", "5432"),
            user=env("HRP_DB_USER"),
            password=env("HRP_DB_PASSWORD"),
            database=env("HRP_DB_NAME"),
        )

    def missing(self) -> tuple[str, ...]:
        required = {
            "HRP_DB_HOST": self.host,
            "HRP_DB_USER": self.user,
            "HRP_DB_PASSWORD": self.password,
            "HRP_DB_NAME": self.database,
        }
        return tuple(k for k, v in required.items() if not v)

    @property
    def dsn(self) -> str:
        return (
            f"postgresql+asyncpg://{self.user}:{self.password}"
            f"@{self.host}:{self.port}/{self.database}"
        )


@dataclass(frozen=True)
class CollabConfig:
    """协作平台待办回写配置。"""

    base_url: str = ""
    token: str = ""

    @classmethod
    def from_env(cls) -> "CollabConfig":
        return cls(base_url=env("COLLAB_BASE_URL").rstrip("/"), token=env("COLLAB_TOKEN"))

    def missing(self) -> tuple[str, ...]:
        required = {"COLLAB_BASE_URL": self.base_url, "COLLAB_TOKEN": self.token}
        return tuple(k for k, v in required.items() if not v)


@dataclass(frozen=True)
class ModelConfig:
    """院内 OpenAI-compatible 端点配置。"""

    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout: float = 60.0
    max_retries: int = 3

    @classmethod
    def from_env(cls) -> "ModelConfig":
        def _f(name: str, default: float) -> float:
            try:
                return float(env(name, str(default)))
            except ValueError:
                return default

        def _i(name: str, default: int) -> int:
            try:
                return int(env(name, str(default)))
            except ValueError:
                return default

        return cls(
            base_url=env("MODEL_BASE_URL").rstrip("/"),
            api_key=env("MODEL_API_KEY"),
            model=env("MODEL_NAME"),
            timeout=_f("MODEL_TIMEOUT", 60.0),
            max_retries=max(0, _i("MODEL_MAX_RETRIES", 3)),
        )

    def missing(self) -> tuple[str, ...]:
        required = {"MODEL_BASE_URL": self.base_url, "MODEL_NAME": self.model}
        return tuple(k for k, v in required.items() if not v)


@dataclass(frozen=True)
class AppConfig:
    """运行期总配置。"""

    hrp: HrpConfig = field(default_factory=HrpConfig.from_env)
    collab: CollabConfig = field(default_factory=CollabConfig.from_env)
    model: ModelConfig = field(default_factory=ModelConfig.from_env)
    inbox: str = field(default_factory=lambda: env("SETTLEMENT_INBOX", "watch/settlement-inbox"))
    fee_tolerance_env: str = field(default_factory=lambda: env("FEE_RECONCILE_TOLERANCE", "0.01"))

    @classmethod
    def from_env(cls) -> "AppConfig":
        return cls()

    def doctor(self) -> dict[str, list[str]]:
        """返回各组缺失的配置键，供启动错态提示「缺哪一项」。"""
        return {
            "hrp": list(self.hrp.missing()),
            "collab": list(self.collab.missing()),
            "model": list(self.model.missing()),
        }


def require(*groups: str) -> None:
    """要求指定配置组齐全，否则抛错。"""
    cfg = AppConfig.from_env()
    missing: list[str] = []
    for group in groups:
        missing.extend(cfg.doctor().get(group, []))
    if missing:
        raise MissingConfigError(tuple(dict.fromkeys(missing)))
