"""AgentCop — the Agent Accountability Agency."""
__version__ = "0.1.0"

from agentcop.agency import AgentCop  # noqa: E402
from agentcop.registry import Registry  # noqa: E402

__all__ = ["AgentCop", "Registry", "__version__"]
