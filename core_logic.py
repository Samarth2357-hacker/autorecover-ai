import json
from msg_generator import MsgEngine
from schema import ActionLog, MerchConfig, PaymentRecord, RecoveryTask

class RecoveryWorker:
    def __init__(self, db_conn):
        self.db = db_conn

    def write_audit(self, t_id, ev, rsn, data=None):
        log = ActionLog(task_id=t_id, event=ev, reason=rsn, raw_json=json.dumps(data) if data else None)
        self.db.add(log)
        self.db.commit()

    def catch_event(self, payload):
        data = payload.get("payload", {}).get("payment", {}).get("entity", {})
        
        p_id = data.get("id")
        notes = data.get("notes", {})
        m_id = notes.get("merch_id", "merch_1")
        err = data.get("error_code", "ERR")
        desc = data.get("error_description", "failed")
        amt = float(data.get("amount", 0)) / 100.0

        # fetch dynamic merch limits
        cfg = self.db.query(MerchConfig).filter(MerchConfig.id == m_id).first()
        limit = cfg.spam_limit if cfg else 3

        # 1. log the payment
        rec = self.db.query(PaymentRecord).filter(PaymentRecord.id == p_id).first()
        if not rec:
            rec = PaymentRecord(
                id=p_id, uid=data.get("customer_id", "guest"), merch_id=m_id,
                full_name=notes.get("name", "User"), val=amt, 
                tier=notes.get("tier", "Pro"), lang=notes.get("lang", "en")
            )
            self.db.add(rec)
            self.db.commit()

        # 2. strict idempotency lock (prevents 2am race condition)
        task = self.db.query(RecoveryTask).filter(RecoveryTask.pay_id == p_id).first()
        if not task:
            task = RecoveryTask(
                id=f"tsk_{p_id}", pay_id=p_id, 
                issue_type=MsgEngine.figure_out_error(err, desc), rzp_code=err
            )
            self.db.add(task)
            self.db.commit()
            self.write_audit(task.id, "BOOT", f"caught hook for {err}")

        return self.fire_rules(task, rec, limit)

    def fire_rules(self, task, rec, limit):
        # hard stop
        if task.ping_count >= limit:
            task.current_status = "SUPPORT_TICKET"
            self.db.commit()
            self.write_audit(task.id, "LOCKED", f"hit {limit} max retries")
            return task

        issue = task.issue_type
        task.ping_count += 1

        if issue == "BROKE":
            task.current_status = "WILL_RETRY"
            self.db.commit()
            self.write_audit(task.id, "QUEUED", "low balance. scheduling silent retry.")
        else:
            task.current_status = "WHATSAPP_SENT"
            url = f"https://rzp.io/r/{task.pay_id}"
            out = MsgEngine.craft_whatsapp(rec.full_name, rec.val, rec.tier, issue, rec.lang, url)
            self.db.commit()
            self.write_audit(task.id, "MSG_PUSHED", "fired msg to user", out)

        return task

    def mark_paid(self, p_id, val):
        task = self.db.query(RecoveryTask).filter(RecoveryTask.pay_id == p_id).first()
        if task:
            task.current_status = "RECOVERED"
            task.cash_saved = val
            self.db.commit()
            self.write_audit(task.id, "WIN", f"secured Rs.{val}")