"""Domain errors for portfolio operations. The service maps these to 4xx."""


class PortfolioError(ValueError):
    """An operation the accounting rules forbid (oversell, duplicate, bad state)."""


class DuplicateTransaction(PortfolioError):
    """An idempotency key that was already recorded."""


class InvalidTransition(PortfolioError):
    """A lifecycle transition the state machine does not allow."""
