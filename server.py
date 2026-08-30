import hmac
import hashlib
import os
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request, Body
from db_setup import fetch_db, build_tables
from core_logic import RecoveryWorker
from schema import RecoveryTask, PaymentRecord

build_tables()
app = FastAPI(title="AutoRecover Pro")

def validate_rzp_sig(raw: bytes, sig: str):
    secret = os.getenv("RZP_SECRET", "local_hackathon_key")
    expected = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(status_code=400, detail="sig mismatch dropped")

@app.post("/webhook/rzp")
async def hook_receiver(
    req: Request, 
    bg_worker: BackgroundTasks, 
    payload: dict = Body(...),  # <-- THIS LINE ADDS THE TEXT BOX TO THE DASHBOARD
    db = Depends(fetch_db),
    x_razorpay_signature: str = Header(default="dev_skip")
):
    if payload.get("event") != "payment.failed":
        return {"note": "ignored"}

    if os.getenv("ENV") == "prod":
        body_bytes = await req.body()
        validate_rzp_sig(body_bytes, x_razorpay_signature)

    worker = RecoveryWorker(db)
    bg_worker.add_task(worker.catch_event, payload)
    
    return {"status": "ok", "msg": "queued fast"}

@app.get("/metrics")
def get_metrics(db = Depends(fetch_db)):
    total = db.query(RecoveryTask).count()
    wins = db.query(RecoveryTask).filter(RecoveryTask.current_status == "RECOVERED").all()
    
    saved = sum([w.cash_saved for w in wins])
    risk = sum([r.val for r in db.query(PaymentRecord).all()])
    
    return {
        "bounces": total,
        "saved_count": len(wins),
        "win_rate": round((len(wins) / total * 100) if total else 0, 1),
        "total_risk_inr": round(risk, 2),
        "total_saved_inr": round(saved, 2)
    }