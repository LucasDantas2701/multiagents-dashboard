from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .agents import CoordinatorAgent, StateStore
from .models import Order
from .intelligence import LanguageIntake


app = FastAPI(
    title="Central de Pedidos Multiagente",
    version="1.0.0",
    description="API operacional para processamento auditável de pedidos.",
)
store = StateStore()


class OrderRequest(BaseModel):
    order_id: str = Field(min_length=1, max_length=100)
    item: str = Field(default="", max_length=100)
    quantity: int = Field(default=0, ge=0, le=1000)
    neighborhood: str = Field(default="", max_length=100)
    logistics_fail: bool = False
    free_text: str | None = None


class StockRequest(BaseModel):
    quantity: int = Field(ge=0, le=100000)


@app.post("/orders")
def create_order(request: OrderRequest):
    item = request.item.strip().lower()
    quantity = request.quantity
    neighborhood = request.neighborhood.strip()

    if request.free_text:
        parsed = LanguageIntake().parse(request.free_text)
        item = item or parsed["item"]
        quantity = quantity or parsed["quantity"]
        neighborhood = neighborhood or parsed["neighborhood"]

    order = Order(
        order_id=request.order_id.strip(),
        item=item,
        quantity=quantity,
        neighborhood=neighborhood,
    )
    result = CoordinatorAgent().run(order, store, request.logistics_fail)
    store.database.save_order(result)
    return {
        "order_id": result.order.order_id,
        "status": result.status,
        "protocol": result.protocol,
        "reason": result.reason,
        "events": [event.__dict__ for event in result.events],
        "proposals": [proposal.__dict__ for proposal in result.proposals],
    }


@app.get("/orders")
def list_orders():
    return store.database.orders()


@app.get("/orders/{order_id}")
def get_order(order_id: str):
    order = store.database.order(order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Pedido não encontrado.")
    return order


@app.post("/orders/{order_id}/cancel")
def cancel_order(order_id: str):
    result = store.database.cancel_order(order_id)
    if not result["success"]:
        raise HTTPException(status_code=409, detail=result["reason"])
    return result


@app.get("/inventory")
def inventory():
    return store.database.inventory()


@app.put("/inventory/{item}")
def update_inventory(item: str, request: StockRequest):
    if not store.database.adjust_stock(item, request.quantity):
        raise HTTPException(status_code=400, detail="Quantidade inválida.")
    return {"item": item.lower(), "quantity": request.quantity}
