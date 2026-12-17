import argparse

from src.agents import CoordinatorAgent, StateStore
from src.models import Order


def main() -> None:
    parser = argparse.ArgumentParser(description="Processa pedidos pela equipe multiagente")
    parser.add_argument("--id", default="P001")
    parser.add_argument("--item", choices=["camiseta", "calça", "tênis"], default="camiseta")
    parser.add_argument("--quantity", type=int, default=2)
    parser.add_argument("--neighborhood", choices=["Centro", "Norte", "Sul", "Outro"], default="Centro")
    parser.add_argument("--logistics-fail", action="store_true")
    parser.add_argument("--db", default="data/orders.db")
    args = parser.parse_args()

    store = StateStore(args.db)
    result = CoordinatorAgent().run(
        Order(args.id, args.item, args.quantity, args.neighborhood),
        store,
        args.logistics_fail,
    )
    store.database.save_order(result)

    print(f"Status: {result.status}")
    print(f"Resultado: {result.reason}")
    if result.protocol:
        print(f"Protocolo: {result.protocol}")
    for event in result.events:
        print(f"{event.step}. {event.agent}: {event.action} -> {event.result}")


if __name__ == "__main__":
    main()
