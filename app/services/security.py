from functools import wraps
from typing import Callable

from flask import abort
from flask_login import current_user, login_required


def role_required(*roles: str) -> Callable:
    """Restrict route access to authenticated users holding one of the specified roles."""

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        @login_required
        def wrapper(*args, **kwargs):
            if not current_user.is_active:
                abort(403)
            if not current_user.has_role(*roles):
                abort(403)
            return func(*args, **kwargs)

        return wrapper

    return decorator


def ensure_customer_access(customer_id: int) -> None:
    """Ensure a logged-in customer can only view their own financial records."""
    if current_user.has_role("admin", "staff"):
        return
    if current_user.is_customer and current_user.customer_profile:
        if current_user.customer_profile.id == customer_id:
            return
    abort(403)
