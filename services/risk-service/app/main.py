from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(title="Mini Tamara Risk Service")

class RiskRequest(BaseModel):
    customer_id: str
    merchant: str
    amount: float
    payment_method: str

class RiskResponse(BaseModel):
    approved: bool
    score: int
    reason: str

@app.post("/risk/evaluate", response_model=RiskResponse)
def evaluate_risk(payload: RiskRequest):
    score = 0
    reason = "auto_approved"

    if payload.amount > 2000:
        score -= 50
        reason = "high_amount"

    if payload.merchant.lower() in ["test-fraud-merchant"]:
        score -= 100
        reason = "fraud_merchant"

    approved = score >= -40

    return RiskResponse(
        approved=approved,
        score=score,
        reason=reason,
    )

@app.get("/health")
def health():
    return {"status": "ok"}
