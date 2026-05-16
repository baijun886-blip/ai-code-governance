"""Base Agent class for all governance agents."""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any
from datetime import datetime
import logging

logger = logging.getLogger(__name__)


@dataclass
class AgentResult:
    """Standard result container from any agent."""
    agent_name: str
    success: bool
    data: dict[str, Any] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    duration_ms: float = 0.0


class BaseAgent(ABC):
    """Abstract base class for all governance agents."""

    def __init__(self, name: str, config: dict | None = None):
        self.name = name
        self.config = config or {}
        self.logger = logging.getLogger(f"agent.{name}")

    @abstractmethod
    def execute(self, context: dict[str, Any]) -> AgentResult:
        """Execute the agent's primary task.

        Args:
            context: Shared context dict with data from previous agents.

        Returns:
            AgentResult with findings/outputs.
        """
        ...

    def validate_input(self, context: dict[str, Any], required_keys: list[str]) -> list[str]:
        """Validate that required keys exist in context."""
        missing = [k for k in required_keys if k not in context]
        if missing:
            self.logger.warning(f"Missing required context keys: {missing}")
        return missing

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name='{self.name}'>"
