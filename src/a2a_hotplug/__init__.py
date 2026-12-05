"""a2a-hotplug: LangChain middleware that lets your agent discover, add and
call A2A agents at runtime. See middleware.py for the full contract."""

from .middleware import A2AMiddleware, JsonFileStore

__all__ = ["A2AMiddleware", "JsonFileStore"]
__version__ = "0.1.1"
