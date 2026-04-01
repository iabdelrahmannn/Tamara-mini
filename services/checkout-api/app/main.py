from fastapi import FastAPI, HTTPException, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session
from .db import SessionLocal, engine
from .models import Base, Order, Installment
from .auth import require_api_key
import httpx
import uuid
import os
from datetime import datetime, timedelta

app = FastAPI(title="Mini Tamara Checkout API")


# --- Pydantic schemas ---

class CheckoutRequest(BaseModel):
    customer_id: str
    merchant: str
    amount: float
    payment_method: str


class InstallmentOut(BaseModel):
    installment_number: int
    due_date: datetime
    amount: float


class CheckoutResponse(BaseModel):
    order_id: str
    status: str
    approved: bool
    installments: list[InstallmentOut] | None = None


class OrderOut(BaseModel):
    order_id: str
    customer_id: str
    merchant: str
    amount: float
    status: str
    approved: bool
    installments: list[InstallmentOut] | None = None


# --- Dependencies ---

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


RISK_SERVICE_URL = os.getenv("RISK_SERVICE_URL", "http://localhost:9000/risk/evaluate")


# --- Helpers ---

def _order_to_out(order: Order) -> OrderOut:
    insts = [
        InstallmentOut(
            installment_number=i.installment_number,
            due_date=i.due_date,
            amount=i.amount,
        )
        for i in order.installments
    ]
    return OrderOut(
        order_id=order.id,
        customer_id=order.customer_id,
        merchant=order.merchant,
        amount=order.amount,
        status=order.status,
        approved=order.status == "approved",
        installments=insts if insts else None,
    )


# --- Endpoints ---

@app.post("/checkout", response_model=CheckoutResponse, dependencies=[Depends(require_api_key)])
async def checkout(payload: CheckoutRequest, db: Session = Depends(get_db)):
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.post(RISK_SERVICE_URL, json=payload.model_dump())
        except httpx.RequestError:
            raise HTTPException(status_code=503, detail="Risk service unavailable")

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail="Risk check failed")

    risk_result = resp.json()
    approved = risk_result.get("approved", False)

    order_id = str(uuid.uuid4())
    status = "approved" if approved else "declined"

    order = Order(
        id=order_id,
        customer_id=payload.customer_id,
        merchant=payload.merchant,
        amount=payload.amount,
        status=status,
    )
    db.add(order)

    installments_out: list[InstallmentOut] | None = None

    if approved and payload.payment_method.upper() == "BNPL":
        base_amount = round(payload.amount / 3, 2)
        installments_out = []
        for i in range(3):
            due_date = datetime.utcnow() + timedelta(days=30 * (i + 1))
            inst = Installment(
                order_id=order_id,
                installment_number=i + 1,
                due_date=due_date,
                amount=base_amount,
            )
            db.add(inst)
            installments_out.append(
                InstallmentOut(installment_number=i + 1, due_date=due_date, amount=base_amount)
            )

    db.commit()

    return CheckoutResponse(
        order_id=order_id,
        status=status,
        approved=approved,
        installments=installments_out,
    )


@app.get("/orders/{order_id}", response_model=OrderOut, dependencies=[Depends(require_api_key)])
def get_order(order_id: str, db: Session = Depends(get_db)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return _order_to_out(order)


@app.get("/orders", response_model=list[OrderOut], dependencies=[Depends(require_api_key)])
def list_orders(customer_id: str | None = Query(default=None), db: Session = Depends(get_db)):
    query = db.query(Order)
    if customer_id:
        query = query.filter(Order.customer_id == customer_id)
    return [_order_to_out(o) for o in query.all()]


@app.get("/health")
def health():
    return {"status": "ok"}
