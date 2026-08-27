class ToolRegistryError(ValueError):
    """Base error for Tool Registry contract violations."""


class DuplicateToolError(ToolRegistryError):
    """Raised when a Tool name is registered more than once."""


class UnknownToolError(ToolRegistryError):
    """Raised when a Tool name is not registered."""


class InvalidToolArgumentsError(ToolRegistryError):
    """Raised when Tool arguments fail the registered input schema."""
