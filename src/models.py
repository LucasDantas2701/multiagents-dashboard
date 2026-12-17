from dataclasses import dataclass, field
from typing import Any, Literal


Status = Literal["RECEIVED", "CHECKING_STOCK", "PLANNING_LOGISTICS", "VALIDATING", "COMMITTED", "PENDING", "FAILED", "CANCELLED"]


@dataclass
class Order:
    order_id: str
    item: str
    quantity: int
    neighborhood: str


@dataclass
class Message:
    sender: str
    receiver: str
    kind: str
    payload: dict[str, Any]


@dataclass
class Event:
    step: int
    agent: str
    action: str
    result: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class Proposal:
    agent: str
    approved: bool
    reason: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class SimulationResult:
    order: Order
    status: Status
    protocol: str | None
    reason: str
    events: list[Event]
    proposals: list[Proposal]
