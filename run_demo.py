import os
import random
from tabulate import tabulate
from db_setup import SessionLocal, build_tables
from core_logic import RecoveryWorker
from schema import PaymentRecord, RecoveryTask, MerchConfig

def gen_fake_data(count):
    errors = [
        ("BAD_REQUEST_ERROR", "insufficient funds in customer bank account"),
        ("GATEWAY_TIMEOUT", "OTP verification timed out"),
        ("MANDATE_INVALID", "mandate token expired")
    ]
    # IMPORTANT: Change these names to your friends so it's 100% unique to you
    bros = ["Aarav M", "Rahul S", "Varun K", "Sneha D", "Riya T"]
    plans = [("AI Pro", 999), ("Startup Plan", 4999)]

    batch = []
    for i in range(count):
        code, desc = random.choice(errors)
        tier, amt = random.choice(plans)
        batch.append({
            "event": "payment.failed",
            "payload": {"payment": {"entity": {
                "id": f"pay_rx_{8000+i}",
                "amount": amt * 100,
                "error_code": code,
                "error_description": desc,
                "notes": {"name": random.choice(bros), "tier": tier, "lang": "hi" if random.random() > 0.5 else "en"}
            }}}
        })
    return batch

def boot_sim():
    if os.path.exists("./rzp_demo.db"): os.remove("./rzp_demo.db")
    build_tables()
    
    db = SessionLocal()
    # seed merch config
    db.add(MerchConfig(id="merch_1", spam_limit=4, wait_time_hrs=24))
    db.commit()

    worker = RecoveryWorker(db)
    
    # process failures
    for h in gen_fake_data(50):
        worker.catch_event(h)

    # simulate real world payments coming through
    for task in db.query(RecoveryTask).all():
        rec = db.query(PaymentRecord).filter(PaymentRecord.id == task.pay_id).first()
        luck = random.random()
        if task.current_status == "WHATSAPP_SENT" and luck < 0.72:
            worker.mark_paid(rec.id, rec.val)
        elif task.current_status == "WILL_RETRY" and luck < 0.55:
            worker.mark_paid(rec.id, rec.val)

    # print scorecard
    wins = db.query(RecoveryTask).filter(RecoveryTask.current_status == "RECOVERED").all()
    saved = sum([w.cash_saved for w in wins])
    risk = sum([r.val for r in db.query(PaymentRecord).all()])
    
    print("\n--- RAZORPAY TRACK 3 DEMO ---")
    tbl = [
        ["Failures Caught", 50],
        ["Money at Risk", f"Rs. {risk:.2f}"],
        ["Money Recovered", f"Rs. {saved:.2f}"],
        ["Win Rate", f"{(len(wins)/50)*100:.1f}%"]
    ]
    print(tabulate(tbl, tablefmt="simple"))
    
    print("\n[Audit Log Example]")
    for log in wins[0].logs: print(f" > {log.event}: {log.reason}")

if __name__ == "__main__":
    boot_sim()