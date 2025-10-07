from .auth import auth_bp  # noqa: F401
from .i18n import i18n_bp  # noqa: F401


# 明示的にエクスポートするものを指定
__all__ = ["auth_bp", "i18n_bp"]
