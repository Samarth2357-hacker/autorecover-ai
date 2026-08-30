from datetime import datetime
from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship
from db_setup import Base

# fixes the "hardcoded rules" con - each merchant can set their own rules
class MerchConfig(Base):
    __tablename__ = "merch_configs"
    id = Column(String(64), primary_key=True)
    spam_limit = Column(Integer, default=3)
    wait_time_hrs = Column(Integer, default=24)

class PaymentRecord(Base):
    __tablename__ = "payment_records"
    id = Column(String(64), primary_key=True, index=True)
    uid = Column(String(64), index=True)
    merch_id = Column(String(64), ForeignKey("merch_configs.id"), default="merch_1")
    full_name = Column(String(128))
    phone_num = Column(String(20))
    lang = Column(String(10), default="en")
    val = Column(Float, nullable=False)
    tier = Column(String(64), default="Basic")
    created_at = Column(DateTime, default=datetime.utcnow)

class RecoveryTask(Base):
    __tablename__ = "recovery_tasks"
    id = Column(String(64), primary_key=True)
    pay_id = Column(String(64), ForeignKey("payment_records.id"), unique=True)
    current_status = Column(String(32), default="START")
    issue_type = Column(String(32), default="UNKNOWN")
    rzp_code = Column(String(64))
    ping_count = Column(Integer, default=0)
    cash_saved = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    logs = relationship("ActionLog", backref="task", cascade="all, delete-orphan")

class ActionLog(Base):
    __tablename__ = "action_logs"
    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(String(64), ForeignKey("recovery_tasks.id"))
    event = Column(String(64))
    reason = Column(Text)
    raw_json = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)