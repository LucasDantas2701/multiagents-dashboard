import sqlite3
import json
from pathlib import Path


class SQLiteStore:
    def __init__(self, db_path: str = "data/orders.db") -> None:
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.db_path = db_path
        self._initialize()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self) -> None:
        with self.connect() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS inventory (
                    item TEXT PRIMARY KEY,
                    quantity INTEGER NOT NULL CHECK(quantity >= 0)
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id TEXT,
                    actor TEXT NOT NULL,
                    action TEXT NOT NULL,
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS orders (
                    order_id TEXT PRIMARY KEY,
                    item TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    neighborhood TEXT NOT NULL,
                    status TEXT NOT NULL,
                    protocol TEXT,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    events_json TEXT NOT NULL,
                    proposals_json TEXT NOT NULL
                );
            """)
            initial_stock = {"camiseta": 8, "calça": 3, "tênis": 1}
            for item, quantity in initial_stock.items():
                connection.execute(
                    "INSERT OR IGNORE INTO inventory(item, quantity) VALUES (?, ?)",
                    (item, quantity),
                )

    def stock(self, item: str) -> int:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT quantity FROM inventory WHERE item = ?", (item.lower(),)
            ).fetchone()
        return row["quantity"] if row else 0

    def reserve(self, item: str, quantity: int) -> bool:
        item = item.lower()
        with self.connect() as connection:
            row = connection.execute(
                "SELECT quantity FROM inventory WHERE item = ?", (item,),
            ).fetchone()
            if not row or row["quantity"] < quantity:
                return False
            connection.execute(
                "UPDATE inventory SET quantity = quantity - ? WHERE item = ?",
                (quantity, item),
            )
        return True

    def release(self, item: str, quantity: int) -> None:
        with self.connect() as connection:
            connection.execute(
                "UPDATE inventory SET quantity = quantity + ? WHERE item = ?",
                (quantity, item.lower()),
            )

    def inventory(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT item, quantity FROM inventory ORDER BY item"
            ).fetchall()
        return [dict(row) for row in rows]

    def save_order(self, result) -> None:
        from dataclasses import asdict

        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO orders
                (order_id, item, quantity, neighborhood, status, protocol, reason, events_json, proposals_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(order_id) DO UPDATE SET
                    item=excluded.item,
                    quantity=excluded.quantity,
                    neighborhood=excluded.neighborhood,
                    status=excluded.status,
                    protocol=excluded.protocol,
                    reason=excluded.reason,
                    events_json=excluded.events_json,
                    proposals_json=excluded.proposals_json
                """,
                (
                    result.order.order_id,
                    result.order.item,
                    result.order.quantity,
                    result.order.neighborhood,
                    result.status,
                    result.protocol,
                    result.reason,
                    json.dumps([asdict(event) for event in result.events], ensure_ascii=False),
                    json.dumps([asdict(proposal) for proposal in result.proposals], ensure_ascii=False),
                ),
            )
            connection.execute(
                "INSERT INTO audit_log(order_id, actor, action, detail) VALUES (?, 'Sistema', 'processar_pedido', ?)",
                (result.order.order_id, f"Status {result.status}: {result.reason}"),
            )

    def orders(self) -> list[dict]:
        with self.connect() as connection:
            rows = connection.execute(
                "SELECT order_id, item, quantity, neighborhood, status, protocol, reason, created_at FROM orders ORDER BY created_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def order(self, order_id: str) -> dict | None:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT * FROM orders WHERE order_id = ?", (order_id,),
            ).fetchone()
        return dict(row) if row else None

    def cancel_order(self, order_id: str) -> dict:
        with self.connect() as connection:
            row = connection.execute(
                "SELECT item, quantity, status FROM orders WHERE order_id = ?",
                (order_id,),
            ).fetchone()
            if not row:
                return {"success": False, "reason": "Pedido não encontrado."}
            if row["status"] == "CANCELLED":
                return {"success": False, "reason": "Pedido já está cancelado."}
            if row["status"] == "COMMITTED":
                connection.execute(
                    "UPDATE inventory SET quantity = quantity + ? WHERE item = ?",
                    (row["quantity"], row["item"]),
                )
            connection.execute(
                "UPDATE orders SET status = 'CANCELLED', reason = 'Cancelado pelo usuário.' WHERE order_id = ?",
                (order_id,),
            )
            connection.execute(
                "INSERT INTO audit_log(order_id, actor, action, detail) VALUES (?, 'Operador', 'cancelar', 'Pedido cancelado pelo usuário.')",
                (order_id,),
            )
        return {"success": True, "reason": "Pedido cancelado e recursos devolvidos quando aplicável."}

    def adjust_stock(self, item: str, quantity: int) -> bool:
        if quantity < 0:
            return False
        with self.connect() as connection:
            connection.execute(
                "INSERT INTO inventory(item, quantity) VALUES (?, ?) ON CONFLICT(item) DO UPDATE SET quantity = excluded.quantity",
                (item.lower(), quantity),
            )
            connection.execute(
                "INSERT INTO audit_log(order_id, actor, action, detail) VALUES (NULL, 'Operador', 'ajustar_estoque', ?)",
                (f"{item}: quantidade ajustada para {quantity}",),
            )
        return True
