import pytest

from src.agents import CoordinatorAgent, StateStore
from src.models import Order


@pytest.fixture
def store(tmp_path):
    return StateStore(str(tmp_path / "test.db"))


def test_complete_order_is_committed(store):
    result = CoordinatorAgent().run(Order("P001", "camiseta", 2, "Centro"), store)
    store.database.save_order(result)
    assert result.status == "COMMITTED"
    assert result.protocol is not None
    assert store.database.orders()[0]["order_id"] == "P001"


def test_missing_quantity_keeps_order_pending(store):
    result = CoordinatorAgent().run(Order("P002", "camiseta", 0, "Centro"), store)
    assert result.status == "PENDING"


def test_insufficient_stock_keeps_order_pending(store):
    result = CoordinatorAgent().run(Order("P003", "tênis", 2, "Centro"), store)
    assert result.status == "PENDING"
    assert "Estoque insuficiente" in result.reason


def test_logistics_failure_triggers_replan_and_release(store):
    result = CoordinatorAgent().run(Order("P004", "camiseta", 2, "Centro"), store, logistics_fail=True)
    assert result.status == "PENDING"
    assert any(event.action == "reverter reserva" for event in result.events)


def test_all_runs_produce_traceable_events(store):
    result = CoordinatorAgent().run(Order("P005", "calça", 1, "Norte"), store)
    assert len(result.events) >= 4


def test_stock_persists_between_store_instances(tmp_path):
    db = str(tmp_path / "persistent.db")
    first = StateStore(db)
    result = CoordinatorAgent().run(Order("P006", "camiseta", 2, "Centro"), first)
    assert result.status == "COMMITTED"

    second = StateStore(db)
    assert second.stock("camiseta") == 6


def test_cancel_committed_order_releases_stock(store):
    result = CoordinatorAgent().run(Order("P007", "camiseta", 2, "Centro"), store)
    store.database.save_order(result)
    operation = store.database.cancel_order("P007")
    assert operation["success"] is True
    assert store.stock("camiseta") == 8


def test_duplicate_order_is_not_reserved_twice(store):
    first = CoordinatorAgent().run(Order("P008", "camiseta", 2, "Centro"), store)
    store.database.save_order(first)
    second = CoordinatorAgent().run(Order("P008", "camiseta", 2, "Centro"), store)
    assert "já processado" in second.reason
    assert store.stock("camiseta") == 6


def test_adjust_stock_updates_persisted_inventory(store):
    assert store.database.adjust_stock("calça", 12) is True
    assert store.stock("calça") == 12


def test_high_quantity_requires_risk_review(store):
    result = CoordinatorAgent().run(Order("P009", "camiseta", 12, "Centro"), store)
    assert result.status == "PENDING"
    assert any(p.agent == "Gestor de Risco" for p in result.proposals)


def test_stock_conflict_generates_negotiation(store):
    result = CoordinatorAgent().run(Order("P010", "tênis", 2, "Centro"), store)
    assert result.status == "PENDING"
    assert any(p.agent == "Negociador" for p in result.proposals)


def test_language_parser_extracts_supported_fields():
    from src.intelligence import LanguageIntake

    parsed = LanguageIntake().parse("Quero 4 camisetas para entregar no Norte")
    assert parsed == {"item": "camiseta", "quantity": 4, "neighborhood": "Norte"}
