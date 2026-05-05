"""
Agent definitions for the Ecosystem CA Simulator.
Two agent types: A (prey, cyan) and B (predator, magenta).
"""
from enum import IntEnum
from dataclasses import dataclass
from typing import Tuple


class AgentType(IntEnum):
    EMPTY = 0
    A = 1   # Prey (cyan)
    B = 2   # Predator (magenta)


@dataclass
class Agent:
    """Single cell agent with type and optional state."""
    type: AgentType
    age: int = 0
    energy: float = 1.0

    def copy(self) -> "Agent":
        return Agent(type=self.type, age=self.age, energy=self.energy)

    @property
    def is_empty(self) -> bool:
        return self.type == AgentType.EMPTY

    @property
    def is_prey(self) -> bool:
        return self.type == AgentType.A

    @property
    def is_predator(self) -> bool:
        return self.type == AgentType.B


# Default agent instances for empty cells
EMPTY_AGENT = Agent(type=AgentType.EMPTY)

# Constants for simulation
PREY_REPRODUCTION_AGE = 3
PREY_MAX_ENERGY = 1.0
PREDATOR_ENERGY_GAIN = 0.4
PREDATOR_ENERGY_COST = 0.1
PREDATOR_STARVE_THRESHOLD = 0.0
PREDATOR_REPRODUCTION_ENERGY = 0.8
