from dataclasses import dataclass
from typing import Any


class AgentAlreadyRegisteredError(ValueError):
    pass


class AgentNotRegisteredError(KeyError):
    pass


@dataclass(frozen=True)
class AgentDefinition:
    name: str
    agent: Any
    description: str
    capabilities: tuple[str, ...]


class AgentRegistry:
    """
    Central registry of agents available to the harness.

    The registry manages agent definitions and lookup.
    It does not execute agents.
    """

    def __init__(self) -> None:
        self._agents: dict[str, AgentDefinition] = {}

    def register(
        self,
        *,
        name: str,
        agent: Any,
        description: str,
        capabilities: tuple[str, ...] = (),
    ) -> None:

        normalized_name = name.strip().lower()

        if not normalized_name:
            raise ValueError("Agent name cannot be empty.")

        if normalized_name in self._agents:
            raise AgentAlreadyRegisteredError(
                f"Agent already registered: {normalized_name}"
            )

        if agent is None:
            raise ValueError("Cannot register a None agent.")

        self._agents[normalized_name] = AgentDefinition(
            name=normalized_name,
            agent=agent,
            description=description,
            capabilities=tuple(capabilities),
        )

    def get(self, name: str) -> AgentDefinition:

        normalized_name = name.strip().lower()

        definition = self._agents.get(normalized_name)

        if definition is None:
            raise AgentNotRegisteredError(
                f"Agent is not registered: {normalized_name}"
            )

        return definition

    def contains(self, name: str) -> bool:
        return name.strip().lower() in self._agents

    def list_agents(self) -> list[AgentDefinition]:
        return list(self._agents.values())

    def unregister(self, name: str) -> None:

        normalized_name = name.strip().lower()

        if normalized_name not in self._agents:
            raise AgentNotRegisteredError(normalized_name)

        del self._agents[normalized_name]