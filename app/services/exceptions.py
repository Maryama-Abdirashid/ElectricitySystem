class DomainError(Exception):
    """Base exception for business rule failures."""


class ValidationError(DomainError):
    """Raised when input or domain validation fails."""


class DuplicatePeriodError(DomainError):
    """Raised when a meter reading or bill already exists for the billing period."""


class NotFoundError(DomainError):
    """Raised when a requested entity does not exist."""


class AuthorizationError(DomainError):
    """Raised when the current user lacks permission to access a resource."""
