from dataclasses import dataclass
from typing import Protocol

from .models import Event, Message, Order, Proposal, SimulationResult
from .storage import SQLiteStore


class StateStore:
    def __init__(self, db_path: str = "data/orders.db") -> None:
        self.database = SQLiteStore(db_path)
        self._events: list[Event] = []

    def stock(self, item: str) -> int:
        return self.database.stock(item)

    def reserve(self, item: str, quantity: int) -> bool:
        return self.database.reserve(item, quantity)

    def release(self, item: str, quantity: int) -> None:
        self.database.release(item, quantity)

    def add_event(self, agent: str, action: str, result: str, data: dict | None = None) -> None:
        self._events.append(Event(len(self._events) + 1, agent, action, result, data or {}))


class Agent(Protocol):
    name: str

    def handle(self, message: Message, store: StateStore) -> Proposal:
        ...


@dataclass
class InventoryAgent:
    name: str = "Estoque"

    def handle(self, message: Message, store: StateStore) -> Proposal:
        order: Order = message.payload["order"]
        available = store.stock(order.item)
        if available >= order.quantity:
            store.reserve(order.item, order.quantity)
            store.add_event(self.name, "verificar e reservar", "aprovado", {"item": order.item, "disponivel": available, "reservado": order.quantity})
            return Proposal(self.name, True, "Estoque disponível; reserva criada.", {"available": available, "reserved": order.quantity})
        store.add_event(self.name, "verificar estoque", "rejeitado", {"disponivel": available, "solicitado": order.quantity})
        return Proposal(self.name, False, "Estoque insuficiente.", {"available": available, "requested": order.quantity})


@dataclass
class LogisticsAgent:
    name: str = "Logística"

    def handle(self, message: Message, store: StateStore) -> Proposal:
        order: Order = message.payload["order"]
        fail = message.payload.get("logistics_fail", False)
        if fail:
            store.add_event(self.name, "calcular rota", "falha", {"motivo": "serviço indisponível"})
            return Proposal(self.name, False, "Serviço de logística indisponível.", {"failure": True})

        distances = {"Centro": 2, "Norte": 5, "Sul": 7}
        distance = distances.get(order.neighborhood, 6)
        eta = 30 + distance * 5
        data = {"neighborhood": order.neighborhood, "distance_km": distance, "eta_minutes": eta}
        store.add_event(self.name, "calcular rota", "aprovado", data)
        return Proposal(self.name, True, "Rota disponível.", data)


@dataclass
class ReviewerAgent:
    name: str = "Revisor"

    def handle(self, message: Message, store: StateStore) -> Proposal:
        order: Order = message.payload["order"]
        proposals: list[Proposal] = message.payload["proposals"]
        inventory_ok = next((p.approved for p in proposals if p.agent == "Estoque"), True)
        logistics_ok = next((p.approved for p in proposals if p.agent == "Logística"), True)
        risk_ok = next((p.approved for p in proposals if p.agent == "Gestor de Risco"), True)

        if inventory_ok and logistics_ok and risk_ok:
            store.add_event(self.name, "validar propostas", "aprovado", {"estoque": True, "logistica": True})
            return Proposal(self.name, True, "Todas as evidências confirmadas.", {"authorizes_commit": True})

        reasons = [p.reason for p in proposals if not p.approved]
        store.add_event(self.name, "validar propostas", "pendente", {"motivos": reasons})
        return Proposal(self.name, False, " ".join(reasons), {"authorizes_commit": False})


@dataclass
class RiskAgent:
    name: str = "Gestor de Risco"

    def handle(self, message: Message, store: StateStore) -> Proposal:
        order: Order = message.payload["order"]
        risks: list[str] = []
        if order.quantity > 10:
            risks.append("Pedido acima de 10 unidades requer confirmação adicional.")
        if order.neighborhood == "Outro":
            risks.append("Bairro fora da cobertura padrão.")

        if risks:
            store.add_event(self.name, "avaliar risco", "requer revisao", {"riscos": risks})
            return Proposal(self.name, False, " ".join(risks), {"risk_level": "alto", "riscos": risks})

        store.add_event(self.name, "avaliar risco", "aprovado", {"risk_level": "baixo"})
        return Proposal(self.name, True, "Risco operacional baixo.", {"risk_level": "baixo"})


@dataclass
class NegotiationAgent:
    name: str = "Negociador"

    def handle(self, message: Message, store: StateStore) -> Proposal:
        order: Order = message.payload["order"]
        available = store.stock(order.item)
        alternatives: list[str] = []

        if available > 0:
            alternatives.append(f"Reservar somente {available} unidade(s) disponível(is).")
        alternatives.append("Aguardar reposição.")
        alternatives.append("Cancelar o pedido.")

        store.add_event(self.name, "negociar alternativa", "propostas geradas", {"alternativas": alternatives})
        return Proposal(self.name, False, " ".join(alternatives), {"alternativas": alternatives})


@dataclass
class CoordinatorAgent:
    name: str = "Coordenador"

    def run(self, order: Order, store: StateStore | None = None, logistics_fail: bool = False) -> SimulationResult:
        store = store or StateStore()
        existing = store.database.order(order.order_id)
        if existing:
            if existing["status"] == "CANCELLED":
                store.add_event(self.name, "receber pedido", "rejeitado", {"motivo": "pedido cancelado"})
                return SimulationResult(order, "PENDING", None, "Pedido já foi cancelado.", store._events, [])
            store.add_event(self.name, "receber pedido", "idempotente", {"pedido_anterior": existing["status"]})
            return SimulationResult(order, existing["status"] if existing["status"] in ("COMMITTED", "PENDING", "FAILED") else "PENDING", existing["protocol"], "Pedido já processado; nenhuma nova reserva foi criada.", store._events, [])

        store.add_event(self.name, "receber pedido", "válido", order.__dict__)

        if order.quantity <= 0:
            store.add_event(self.name, "validar pedido", "pendente", {"motivo": "quantidade inválida"})
            return SimulationResult(order, "PENDING", None, "Quantidade deve ser positiva.", store._events, [])
        if not order.neighborhood:
            store.add_event(self.name, "validar pedido", "pendente", {"motivo": "bairro ausente"})
            return SimulationResult(order, "PENDING", None, "Bairro não informado.", store._events, [])

        inventory = InventoryAgent()
        logistics = LogisticsAgent()
        reviewer = ReviewerAgent()
        risk_manager = RiskAgent()
        negotiator = NegotiationAgent()

        risk_assessment = risk_manager.handle(Message(self.name, risk_manager.name, "assess_risk", {"order": order}), store)
        proposals = [risk_assessment]
        if not risk_assessment.approved:
            negotiation = negotiator.handle(Message(self.name, negotiator.name, "negotiate", {"order": order}), store)
            proposals.append(negotiation)
            return SimulationResult(order, "PENDING", None, risk_assessment.reason, store._events, proposals)

        inventory_proposal = inventory.handle(Message(self.name, inventory.name, "check_stock", {"order": order}), store)
        proposals.append(inventory_proposal)
        if not inventory_proposal.approved:
            negotiation = negotiator.handle(Message(self.name, negotiator.name, "negotiate", {"order": order}), store)
            proposals.append(negotiation)
            return SimulationResult(order, "PENDING", None, inventory_proposal.reason, store._events, proposals)

        logistics_proposal = logistics.handle(Message(self.name, logistics.name, "plan_route", {"order": order, "logistics_fail": logistics_fail}), store)
        proposals.append(logistics_proposal)

        if not logistics_proposal.approved:
            store.release(order.item, order.quantity)
            store.add_event(self.name, "reverter reserva", "concluído", {"motivo": "falha de logística"})
            negotiation = negotiator.handle(Message(self.name, negotiator.name, "negotiate", {"order": order}), store)
            proposals.append(negotiation)

            review = reviewer.handle(Message(self.name, reviewer.name, "review", {"order": order, "proposals": proposals}), store)
            proposals.append(review)
            return SimulationResult(order, "PENDING", None, logistics_proposal.reason, store._events, proposals)

        review = reviewer.handle(Message(self.name, reviewer.name, "review", {"order": order, "proposals": proposals}), store)
        proposals.append(review)

        if review.approved:
            protocol = f"PED-{order.order_id}-{order.item[:3].upper()}"
            store.add_event(self.name, "confirmar execução", "aprovado", {"protocol": protocol})
            return SimulationResult(order, "COMMITTED", protocol, "Pedido confirmado pelos agentes.", store._events, proposals)

        return SimulationResult(order, "PENDING", None, "Pedido não autorizado; revise os motivos.", store._events, proposals)
