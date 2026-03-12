"""
MedChain Database Models & Seed Data
SQLite via SQLAlchemy + aiosqlite
"""
import asyncio
import json
import random
from datetime import datetime, timedelta, date
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Date, Text,
    ForeignKey, create_engine, text
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

Base = declarative_base()

# ─── ORM Models ──────────────────────────────────────────────────────────────

class Store(Base):
    __tablename__ = "stores"
    store_id = Column(String, primary_key=True)
    store_name = Column(String)
    city = Column(String)
    state = Column(String)
    store_type = Column(String)  # Tier1 / Tier2
    opening_hours = Column(String)
    manager_id = Column(String)
    latitude = Column(Float)
    longitude = Column(Float)

class Medicine(Base):
    __tablename__ = "medicines"
    medicine_id = Column(String, primary_key=True)
    medicine_name = Column(String)
    category = Column(String)
    manufacturer = Column(String)
    prescription_required = Column(Boolean)
    unit_price = Column(Float)
    shelf_life_days = Column(Integer)
    storage_type = Column(String)  # normal / cold_chain
    schedule_type = Column(String, default="OTC")  # OTC / H / H1 / X

class Inventory(Base):
    __tablename__ = "inventory"
    inventory_id = Column(String, primary_key=True)
    store_id = Column(String, ForeignKey("stores.store_id"))
    medicine_id = Column(String, ForeignKey("medicines.medicine_id"))
    batch_number = Column(String)
    quantity = Column(Integer)
    expiry_date = Column(Date)
    last_restock_date = Column(Date)
    reorder_threshold = Column(Integer)

class Sale(Base):
    __tablename__ = "sales"
    sale_id = Column(String, primary_key=True)
    store_id = Column(String, ForeignKey("stores.store_id"))
    medicine_id = Column(String, ForeignKey("medicines.medicine_id"))
    quantity = Column(Integer)
    sale_timestamp = Column(DateTime)
    prescription_id = Column(String, nullable=True)
    customer_id = Column(String)

class Supplier(Base):
    __tablename__ = "suppliers"
    supplier_id = Column(String, primary_key=True)
    supplier_name = Column(String)
    city = Column(String)
    contact_email = Column(String)
    avg_delivery_days = Column(Float)
    rating = Column(Float)

class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"
    po_id = Column(String, primary_key=True)
    store_id = Column(String, ForeignKey("stores.store_id"))
    supplier_id = Column(String, ForeignKey("suppliers.supplier_id"))
    medicine_id = Column(String, ForeignKey("medicines.medicine_id"))
    order_quantity = Column(Integer)
    order_date = Column(Date)
    expected_delivery_date = Column(Date)
    actual_delivery_date = Column(Date, nullable=True)
    status = Column(String)  # pending / delivered / delayed

class Staff(Base):
    __tablename__ = "staff"
    staff_id = Column(String, primary_key=True)
    name = Column(String)
    role = Column(String)
    store_id = Column(String, ForeignKey("stores.store_id"))
    shift_start = Column(Integer)
    shift_end = Column(Integer)
    experience_years = Column(Float)

class SafetyLog(Base):
    __tablename__ = "safety_logs"
    log_id = Column(String, primary_key=True)
    store_id = Column(String, ForeignKey("stores.store_id"))
    medicine_id = Column(String, ForeignKey("medicines.medicine_id"))
    issue_type = Column(String)
    severity = Column(String)
    reported_at = Column(DateTime)
    resolved = Column(Boolean, default=False)
    resolution_notes = Column(Text, nullable=True)

class TemperatureLog(Base):
    __tablename__ = "temperature_logs"
    log_id = Column(String, primary_key=True)
    store_id = Column(String, ForeignKey("stores.store_id"))
    sensor_id = Column(String)
    temperature = Column(Float)
    timestamp = Column(DateTime)
    is_breach = Column(Boolean, default=False)

class Alert(Base):
    __tablename__ = "alerts"
    alert_id = Column(String, primary_key=True)
    store_id = Column(String, ForeignKey("stores.store_id"))
    alert_type = Column(String)
    description = Column(Text)
    severity = Column(String)  # Low/Medium/High/Critical
    created_at = Column(DateTime)
    status = Column(String, default="open")  # open/acknowledged/resolved
    assigned_to_role = Column(String, nullable=True)
    resolved_by = Column(String, nullable=True)
    resolved_at = Column(DateTime, nullable=True)

class User(Base):
    __tablename__ = "users"
    user_id = Column(String, primary_key=True)
    email = Column(String, unique=True)
    name = Column(String)
    role = Column(String)  # system_admin/ops_manager/compliance_lead/store_manager/pharmacist
    store_id = Column(String, nullable=True)  # null = HQ
    is_active = Column(Boolean, default=True)

class AuditLog(Base):
    __tablename__ = "audit_logs"
    log_id = Column(String, primary_key=True)
    user_id = Column(String, nullable=True)
    agent_name = Column(String, nullable=True)
    action = Column(String)
    entity_type = Column(String)
    entity_id = Column(String, nullable=True)
    details = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)
    trace_id = Column(String, nullable=True)

class AgentTrace(Base):
    __tablename__ = "agent_traces"
    trace_id = Column(String, primary_key=True)
    trigger_type = Column(String)
    trigger_data = Column(Text)  # JSON
    steps = Column(Text)  # JSON array of steps
    final_decision = Column(String)  # SOMA/PULSE
    confidence_score = Column(Float)
    recommendation = Column(Text)
    authority_gate = Column(String)  # system/human
    status = Column(String, default="active")
    created_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

class HumanApproval(Base):
    __tablename__ = "human_approvals"
    approval_id = Column(String, primary_key=True)
    trace_id = Column(String, ForeignKey("agent_traces.trace_id"))
    action_type = Column(String)
    action_data = Column(Text)  # JSON
    required_role = Column(String)
    status = Column(String, default="pending")  # pending/approved/rejected
    requested_at = Column(DateTime, default=datetime.utcnow)
    decided_by = Column(String, nullable=True)
    decided_at = Column(DateTime, nullable=True)
    decision_notes = Column(Text, nullable=True)

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    msg_id = Column(String, primary_key=True)
    session_id = Column(String)
    sender_user_id = Column(String)
    sender_role = Column(String)
    source_store_id = Column(String, nullable=True)
    target_store_id = Column(String, nullable=True)  # null = HQ/AI
    message_type = Column(String)  # store_to_store/store_to_hq/store_to_ai
    content = Column(Text)
    ai_response = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

class PromptVersion(Base):
    __tablename__ = "prompt_versions"
    prompt_id = Column(String, primary_key=True)
    prompt_name = Column(String)
    category = Column(String)  # orchestrator/planner/critic/soma/pulse
    version = Column(Integer, default=1)
    content = Column(Text)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=False)
    is_deployed = Column(Boolean, default=False)
    test_result = Column(Text, nullable=True)
    created_by = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    deployed_at = Column(DateTime, nullable=True)

class DiseaseBulletin(Base):
    __tablename__ = "disease_bulletins"
    bulletin_id = Column(String, primary_key=True)
    disease_name = Column(String)
    region = Column(String)
    severity = Column(String)
    affected_medicines = Column(Text)  # JSON list
    description = Column(Text)
    source = Column(String)
    published_at = Column(DateTime)
    is_active = Column(Boolean, default=True)

class RegulatoryRule(Base):
    __tablename__ = "regulatory_rules"
    rule_id = Column(String, primary_key=True)
    rule_type = Column(String)  # drug_safety/disease_surveillance/pharmacy_compliance
    rule_name = Column(String)
    description = Column(Text)
    conditions = Column(Text)  # JSON
    actions = Column(Text)  # JSON
    severity = Column(String)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class ShortTermMemory(Base):
    __tablename__ = "short_term_memory"
    memory_id = Column(String, primary_key=True)
    session_id = Column(String)
    user_id = Column(String, nullable=True)
    key = Column(String)
    value = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)
    expires_at = Column(DateTime)

class LongTermMemory(Base):
    __tablename__ = "long_term_memory"
    memory_id = Column(String, primary_key=True)
    entity_type = Column(String)  # store/medicine/agent_pattern
    entity_id = Column(String)
    key = Column(String)
    value = Column(Text)
    confidence = Column(Float, default=1.0)
    updated_at = Column(DateTime, default=datetime.utcnow)


# ─── Seed Data Generator ─────────────────────────────────────────────────────

def generate_seed_data():
    stores = [
        {"store_id": "S101", "store_name": "MedChain Andheri", "city": "Mumbai", "state": "Maharashtra",
         "store_type": "Tier1", "opening_hours": "9-21", "manager_id": "M201", "latitude": 19.1136, "longitude": 72.8697},
        {"store_id": "S102", "store_name": "MedChain Pune Central", "city": "Pune", "state": "Maharashtra",
         "store_type": "Tier1", "opening_hours": "9-21", "manager_id": "M202", "latitude": 18.5204, "longitude": 73.8567},
        {"store_id": "S103", "store_name": "MedChain Jaipur East", "city": "Jaipur", "state": "Rajasthan",
         "store_type": "Tier2", "opening_hours": "9-20", "manager_id": "M203", "latitude": 26.9124, "longitude": 75.7873},
        {"store_id": "S104", "store_name": "MedChain Delhi Connaught", "city": "Delhi", "state": "Delhi",
         "store_type": "Tier1", "opening_hours": "9-21", "manager_id": "M204", "latitude": 28.6315, "longitude": 77.2167},
        {"store_id": "S105", "store_name": "MedChain Bangalore Koramangala", "city": "Bangalore", "state": "Karnataka",
         "store_type": "Tier1", "opening_hours": "9-22", "manager_id": "M205", "latitude": 12.9352, "longitude": 77.6245},
        {"store_id": "S106", "store_name": "MedChain Chennai Anna Nagar", "city": "Chennai", "state": "Tamil Nadu",
         "store_type": "Tier1", "opening_hours": "9-21", "manager_id": "M206", "latitude": 13.0827, "longitude": 80.2707},
        {"store_id": "S107", "store_name": "MedChain Hyderabad Banjara Hills", "city": "Hyderabad", "state": "Telangana",
         "store_type": "Tier1", "opening_hours": "9-21", "manager_id": "M207", "latitude": 17.4126, "longitude": 78.4490},
        {"store_id": "S108", "store_name": "MedChain Kolkata Park Street", "city": "Kolkata", "state": "West Bengal",
         "store_type": "Tier2", "opening_hours": "9-20", "manager_id": "M208", "latitude": 22.5726, "longitude": 88.3639},
        {"store_id": "S109", "store_name": "MedChain Ahmedabad SG Road", "city": "Ahmedabad", "state": "Gujarat",
         "store_type": "Tier2", "opening_hours": "9-20", "manager_id": "M209", "latitude": 23.0225, "longitude": 72.5714},
        {"store_id": "S110", "store_name": "MedChain Lucknow Hazratganj", "city": "Lucknow", "state": "Uttar Pradesh",
         "store_type": "Tier2", "opening_hours": "9-20", "manager_id": "M210", "latitude": 26.8467, "longitude": 80.9462},
    ]

    medicines = [
        {"medicine_id": "MED101", "medicine_name": "Crocin 500", "category": "Pain Relief", "manufacturer": "GSK",
         "prescription_required": False, "unit_price": 25.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "OTC"},
        {"medicine_id": "MED102", "medicine_name": "Amoxicillin 250", "category": "Antibiotic", "manufacturer": "Cipla",
         "prescription_required": True, "unit_price": 120.0, "shelf_life_days": 540, "storage_type": "normal", "schedule_type": "H"},
        {"medicine_id": "MED103", "medicine_name": "Insulin Glargine", "category": "Diabetes", "manufacturer": "NovoNordisk",
         "prescription_required": True, "unit_price": 850.0, "shelf_life_days": 365, "storage_type": "cold_chain", "schedule_type": "H"},
        {"medicine_id": "MED104", "medicine_name": "Paracetamol Syrup", "category": "Fever", "manufacturer": "Sun Pharma",
         "prescription_required": False, "unit_price": 60.0, "shelf_life_days": 540, "storage_type": "normal", "schedule_type": "OTC"},
        {"medicine_id": "MED105", "medicine_name": "Azithromycin 500", "category": "Antibiotic", "manufacturer": "Cipla",
         "prescription_required": True, "unit_price": 180.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "H"},
        {"medicine_id": "MED106", "medicine_name": "Metformin 500", "category": "Diabetes", "manufacturer": "USV",
         "prescription_required": True, "unit_price": 45.0, "shelf_life_days": 1095, "storage_type": "normal", "schedule_type": "H"},
        {"medicine_id": "MED107", "medicine_name": "Omeprazole 20", "category": "Gastro", "manufacturer": "Ranbaxy",
         "prescription_required": False, "unit_price": 55.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "OTC"},
        {"medicine_id": "MED108", "medicine_name": "Cetirizine 10", "category": "Allergy", "manufacturer": "Mankind",
         "prescription_required": False, "unit_price": 30.0, "shelf_life_days": 1095, "storage_type": "normal", "schedule_type": "OTC"},
        {"medicine_id": "MED109", "medicine_name": "Atorvastatin 10", "category": "Cardiac", "manufacturer": "Pfizer",
         "prescription_required": True, "unit_price": 220.0, "shelf_life_days": 1095, "storage_type": "normal", "schedule_type": "H"},
        {"medicine_id": "MED110", "medicine_name": "Ondansetron 4", "category": "Antiemetic", "manufacturer": "Cipla",
         "prescription_required": True, "unit_price": 95.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "H"},
        {"medicine_id": "MED111", "medicine_name": "Vitamin D3 60K", "category": "Supplement", "manufacturer": "Abbott",
         "prescription_required": False, "unit_price": 110.0, "shelf_life_days": 1825, "storage_type": "normal", "schedule_type": "OTC"},
        {"medicine_id": "MED112", "medicine_name": "Montelukast 10", "category": "Respiratory", "manufacturer": "MSD",
         "prescription_required": True, "unit_price": 165.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "H"},
        {"medicine_id": "MED113", "medicine_name": "Rabies Vaccine", "category": "Vaccine", "manufacturer": "Sanofi",
         "prescription_required": True, "unit_price": 450.0, "shelf_life_days": 365, "storage_type": "cold_chain", "schedule_type": "H"},
        {"medicine_id": "MED114", "medicine_name": "Dolo 650", "category": "Pain Relief", "manufacturer": "Micro Labs",
         "prescription_required": False, "unit_price": 32.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "OTC"},
        {"medicine_id": "MED115", "medicine_name": "Pantoprazole 40", "category": "Gastro", "manufacturer": "Sun Pharma",
         "prescription_required": False, "unit_price": 75.0, "shelf_life_days": 730, "storage_type": "normal", "schedule_type": "OTC"},
    ]

    suppliers = [
        {"supplier_id": "SUP101", "supplier_name": "Apollo Distributor", "city": "Mumbai", "contact_email": "apollo@dist.com", "avg_delivery_days": 3.0, "rating": 4.5},
        {"supplier_id": "SUP102", "supplier_name": "MedSupply Pvt Ltd", "city": "Delhi", "contact_email": "supply@med.com", "avg_delivery_days": 5.0, "rating": 4.0},
        {"supplier_id": "SUP103", "supplier_name": "ColdPharma Logistics", "city": "Bangalore", "contact_email": "cold@pharma.com", "avg_delivery_days": 2.0, "rating": 4.8},
        {"supplier_id": "SUP104", "supplier_name": "National Med Distributors", "city": "Chennai", "contact_email": "nmd@dist.com", "avg_delivery_days": 4.0, "rating": 3.8},
        {"supplier_id": "SUP105", "supplier_name": "Rajasthan Drug Agency", "city": "Jaipur", "contact_email": "rda@drugs.com", "avg_delivery_days": 6.0, "rating": 3.5},
    ]

    users = [
        {"user_id": "U001", "email": "admin@medchain.com", "name": "Arjun Mehta", "role": "system_admin", "store_id": None},
        {"user_id": "U002", "email": "ops@medchain.com", "name": "Sneha Patel", "role": "ops_manager", "store_id": None},
        {"user_id": "U003", "email": "compliance@medchain.com", "name": "Dr. Rahul Verma", "role": "compliance_lead", "store_id": None},
        {"user_id": "U004", "email": "manager.s101@medchain.com", "name": "Kavya Reddy", "role": "store_manager", "store_id": "S101"},
        {"user_id": "U005", "email": "pharmacist.s101@medchain.com", "name": "Rakesh Sharma", "role": "pharmacist", "store_id": "S101"},
        {"user_id": "U006", "email": "manager.s102@medchain.com", "name": "Amit Joshi", "role": "store_manager", "store_id": "S102"},
        {"user_id": "U007", "email": "pharmacist.s102@medchain.com", "name": "Priya Nair", "role": "pharmacist", "store_id": "S102"},
        {"user_id": "U008", "email": "manager.s103@medchain.com", "name": "Suresh Gupta", "role": "store_manager", "store_id": "S103"},
        {"user_id": "U009", "email": "pharmacist.s103@medchain.com", "name": "Meena Singh", "role": "pharmacist", "store_id": "S103"},
        {"user_id": "U010", "email": "manager.s104@medchain.com", "name": "Ravi Kumar", "role": "store_manager", "store_id": "S104"},
    ]

    # Generate inventory for all stores and medicines
    inventory = []
    inv_id = 1
    today = date.today()
    for store in stores:
        for med in medicines:
            qty = random.randint(5, 150)
            threshold = random.randint(10, 40)
            # Some items near expiry
            if random.random() < 0.1:
                expiry = today + timedelta(days=random.randint(15, 60))
            else:
                expiry = today + timedelta(days=random.randint(90, 730))
            inventory.append({
                "inventory_id": f"INV{inv_id}",
                "store_id": store["store_id"],
                "medicine_id": med["medicine_id"],
                "batch_number": f"B{random.randint(100, 999)}",
                "quantity": qty,
                "expiry_date": expiry,
                "last_restock_date": today - timedelta(days=random.randint(1, 60)),
                "reorder_threshold": threshold,
            })
            inv_id += 1

    # Force some critical inventory situations
    # S101 has low Amoxicillin stock (below threshold)
    for inv in inventory:
        if inv["store_id"] == "S101" and inv["medicine_id"] == "MED102":
            inv["quantity"] = 8
            inv["reorder_threshold"] = 40
        # S102 has insulin near expiry
        if inv["store_id"] == "S102" and inv["medicine_id"] == "MED103":
            inv["expiry_date"] = today + timedelta(days=30)
            inv["quantity"] = 15
        # S103 has overstock
        if inv["store_id"] == "S103" and inv["medicine_id"] == "MED101":
            inv["quantity"] = 250
            inv["reorder_threshold"] = 30

    # Generate sales (past 30 days)
    sales = []
    sale_id = 1
    store_ids = [s["store_id"] for s in stores]
    med_ids = [m["medicine_id"] for m in medicines]
    for day_offset in range(30, 0, -1):
        sale_date = datetime.now() - timedelta(days=day_offset)
        # Each store has 5-20 sales per day
        for store_id in store_ids:
            num_sales = random.randint(5, 20)
            for _ in range(num_sales):
                med = random.choice(medicines)
                sale_hour = random.randint(9, 20)
                sale_ts = sale_date.replace(hour=sale_hour, minute=random.randint(0, 59))
                needs_rx = med["prescription_required"]
                sales.append({
                    "sale_id": f"SALE{sale_id}",
                    "store_id": store_id,
                    "medicine_id": med["medicine_id"],
                    "quantity": random.randint(1, 5),
                    "sale_timestamp": sale_ts,
                    "prescription_id": f"P{random.randint(100, 999)}" if needs_rx else None,
                    "customer_id": f"C{random.randint(100, 9999)}",
                })
                sale_id += 1

    # Staff data
    staff_roles = ["Pharmacist", "Pharmacist", "Store Manager", "Cashier"]
    staff = []
    staff_id = 100
    for store in stores:
        for i, role in enumerate(staff_roles[:3 if store["store_type"] == "Tier2" else 4]):
            shift_start = 9 if i % 2 == 0 else 13
            shift_end = shift_start + 8
            staff.append({
                "staff_id": f"ST{staff_id}",
                "name": random.choice(["Rakesh", "Priya", "Amit", "Kavya", "Suresh", "Meena", "Ravi", "Anita"]) + " " +
                         random.choice(["Sharma", "Nair", "Singh", "Patel", "Kumar", "Reddy", "Joshi", "Gupta"]),
                "role": role,
                "store_id": store["store_id"],
                "shift_start": shift_start,
                "shift_end": shift_end,
                "experience_years": round(random.uniform(1, 12), 1),
            })
            staff_id += 1

    # Temperature logs (last 24 hours, S101 has breach)
    temp_logs = []
    for i in range(24):
        ts = datetime.now() - timedelta(hours=24-i)
        # S101 normal
        temp_logs.append({"log_id": f"T{i*3+1}", "store_id": "S101", "sensor_id": "SENSOR01",
                           "temperature": 2.5 + random.uniform(0, 1), "timestamp": ts, "is_breach": False})
        # S101 breach in hours 10-14
        breach_temp = 9.5 if 10 <= i <= 14 else 3.2 + random.uniform(0, 0.5)
        is_breach = breach_temp > 8.0
        temp_logs.append({"log_id": f"T{i*3+2}", "store_id": "S101", "sensor_id": "SENSOR02",
                           "temperature": breach_temp, "timestamp": ts, "is_breach": is_breach})
        temp_logs.append({"log_id": f"T{i*3+3}", "store_id": "S102", "sensor_id": "SENSOR03",
                           "temperature": 3.0 + random.uniform(0, 0.8), "timestamp": ts, "is_breach": False})

    # Safety logs
    safety_logs = [
        {"log_id": "LOG1", "store_id": "S101", "medicine_id": "MED103",
         "issue_type": "Cold Storage Temperature Breach", "severity": "High",
         "reported_at": datetime.now() - timedelta(hours=6), "resolved": False},
        {"log_id": "LOG2", "store_id": "S102", "medicine_id": "MED102",
         "issue_type": "Expired Medicine Found", "severity": "Medium",
         "reported_at": datetime.now() - timedelta(days=2), "resolved": True},
        {"log_id": "LOG3", "store_id": "S103", "medicine_id": "MED113",
         "issue_type": "Vaccine Storage Protocol Violation", "severity": "High",
         "reported_at": datetime.now() - timedelta(days=1), "resolved": False},
    ]

    # Alerts
    alerts = [
        {"alert_id": "A100", "store_id": "S101", "alert_type": "Stockout Risk",
         "description": "Amoxicillin stock (8 units) below threshold (40 units). Risk of stockout in 2 days.",
         "severity": "High", "created_at": datetime.now() - timedelta(hours=3),
         "status": "open", "assigned_to_role": "ops_manager"},
        {"alert_id": "A101", "store_id": "S101", "alert_type": "Temperature Breach",
         "description": "Insulin cold storage sensor SENSOR02 exceeded 8°C limit. Current: 9.5°C. Batch at risk.",
         "severity": "Critical", "created_at": datetime.now() - timedelta(hours=6),
         "status": "open", "assigned_to_role": "compliance_lead"},
        {"alert_id": "A102", "store_id": "S102", "alert_type": "Expiry Alert",
         "description": "Insulin Glargine batch B401 expires in 30 days. 15 units affected.",
         "severity": "Medium", "created_at": datetime.now() - timedelta(hours=8),
         "status": "open", "assigned_to_role": "store_manager"},
        {"alert_id": "A103", "store_id": "S103", "alert_type": "Overstock",
         "description": "Crocin 500 stock (250 units) is 8x above threshold. Capital locked unnecessarily.",
         "severity": "Low", "created_at": datetime.now() - timedelta(days=1),
         "status": "open", "assigned_to_role": "ops_manager"},
        {"alert_id": "A104", "store_id": "S104", "alert_type": "Supplier Delay",
         "description": "MedSupply Pvt Ltd PO#PO2001 delayed by 3 days. Metformin restock at risk.",
         "severity": "Medium", "created_at": datetime.now() - timedelta(hours=12),
         "status": "open", "assigned_to_role": "ops_manager"},
    ]

    # Purchase orders
    purchase_orders = [
        {"po_id": "PO1001", "store_id": "S101", "supplier_id": "SUP101", "medicine_id": "MED102",
         "order_quantity": 100, "order_date": date.today(), "expected_delivery_date": date.today() + timedelta(days=3),
         "actual_delivery_date": None, "status": "pending"},
        {"po_id": "PO1002", "store_id": "S102", "supplier_id": "SUP103", "medicine_id": "MED103",
         "order_quantity": 20, "order_date": date.today() - timedelta(days=5),
         "expected_delivery_date": date.today() - timedelta(days=3),
         "actual_delivery_date": date.today() - timedelta(days=2), "status": "delivered"},
        {"po_id": "PO1003", "store_id": "S104", "supplier_id": "SUP102", "medicine_id": "MED106",
         "order_quantity": 200, "order_date": date.today() - timedelta(days=3),
         "expected_delivery_date": date.today(), "actual_delivery_date": None, "status": "delayed"},
        {"po_id": "PO1004", "store_id": "S105", "supplier_id": "SUP101", "medicine_id": "MED109",
         "order_quantity": 50, "order_date": date.today() + timedelta(days=-1),
         "expected_delivery_date": date.today() + timedelta(days=2),
         "actual_delivery_date": None, "status": "pending"},
    ]

    # Disease bulletins
    bulletins = [
        {"bulletin_id": "BUL001", "disease_name": "Seasonal Influenza", "region": "Maharashtra",
         "severity": "Moderate", "affected_medicines": json.dumps(["MED101", "MED104", "MED108"]),
         "description": "Flu season peak expected in March 2026. Demand for fever reducers and antihistamines expected to increase 30-40% over next 4 weeks.",
         "source": "ICMR", "published_at": datetime.now() - timedelta(days=2), "is_active": True},
        {"bulletin_id": "BUL002", "disease_name": "Dengue Cluster", "region": "Delhi",
         "severity": "High", "affected_medicines": json.dumps(["MED101", "MED104", "MED114"]),
         "description": "Dengue cluster detected in North Delhi. 45 confirmed cases in last week. Paracetamol demand spike anticipated.",
         "source": "MOHFW", "published_at": datetime.now() - timedelta(days=1), "is_active": True},
        {"bulletin_id": "BUL003", "disease_name": "Antibiotic Resistance Alert", "region": "National",
         "severity": "High", "affected_medicines": json.dumps(["MED102", "MED105"]),
         "description": "CDSCO advisory on antibiotic stewardship. Stricter prescription verification required for Schedule H antibiotics.",
         "source": "CDSCO", "published_at": datetime.now() - timedelta(hours=12), "is_active": True},
    ]

    # Regulatory rules
    reg_rules = [
        {"rule_id": "RR001", "rule_type": "drug_safety",
         "rule_name": "Cold Chain Temperature Threshold",
         "description": "Insulin and vaccine storage must remain between 2-8°C. Breach triggers automatic batch quarantine review.",
         "conditions": json.dumps({"storage_type": "cold_chain", "max_temp": 8.0, "min_temp": 2.0}),
         "actions": json.dumps(["generate_alert", "notify_compliance", "flag_batch"]),
         "severity": "Critical", "is_active": True},
        {"rule_id": "RR002", "rule_type": "drug_safety",
         "rule_name": "Medicine Expiry Protocol",
         "description": "Medicines expiring within 90 days must be flagged. Expired medicines must be quarantined immediately.",
         "conditions": json.dumps({"expiry_threshold_days": 90}),
         "actions": json.dumps(["flag_inventory", "generate_alert", "notify_store_manager"]),
         "severity": "High", "is_active": True},
        {"rule_id": "RR003", "rule_type": "pharmacy_compliance",
         "rule_name": "Schedule H Prescription Verification",
         "description": "All Schedule H medicines require valid prescription before dispensing. Non-compliance triggers audit.",
         "conditions": json.dumps({"schedule_type": ["H", "H1", "X"], "require_prescription": True}),
         "actions": json.dumps(["verify_prescription", "log_sale", "audit_if_missing"]),
         "severity": "High", "is_active": True},
        {"rule_id": "RR004", "rule_type": "pharmacy_compliance",
         "rule_name": "Reorder Quantity Authority Gate",
         "description": "Automated reorder allowed up to 2.5x normal quantity. Above 3x requires Operations Manager approval.",
         "conditions": json.dumps({"auto_threshold": 2.5, "human_threshold": 3.0}),
         "actions": json.dumps(["auto_reorder", "human_approval_required"]),
         "severity": "Medium", "is_active": True},
        {"rule_id": "RR005", "rule_type": "disease_surveillance",
         "rule_name": "Outbreak Demand Adjustment",
         "description": "During active disease bulletins, inventory thresholds increase by 50% for affected medicines.",
         "conditions": json.dumps({"bulletin_active": True, "threshold_multiplier": 1.5}),
         "actions": json.dumps(["adjust_thresholds", "forecast_demand", "recommend_reorder"]),
         "severity": "Medium", "is_active": True},
        {"rule_id": "RR006", "rule_type": "drug_safety",
         "rule_name": "CDSCO Narcotic Reporting",
         "description": "Schedule X medicines must be reported to CDSCO quarterly. Any unusual purchase pattern triggers alert.",
         "conditions": json.dumps({"schedule_type": "X", "reporting_interval_days": 90}),
         "actions": json.dumps(["generate_report", "notify_compliance", "escalate_cdsco"]),
         "severity": "Critical", "is_active": True},
    ]

    # Default prompts
    default_prompts = [
        {"prompt_id": "PROM001", "prompt_name": "Orchestrator Routing", "category": "orchestrator", "version": 1,
         "content": """You are the Orchestrator Agent for MedChain pharmacy management system.
Your role: intake events, classify triggers, route to appropriate agents.

Trigger: {trigger_type}
Data: {trigger_data}

Classify this trigger and decide:
1. What type of event is this? (inventory/cold_chain/demand/supply/workforce/compliance)
2. Priority level? (low/medium/high/critical)
3. Which agent should handle this? (SOMA for strategic, PULSE for real-time operational)
4. What MCP tools are needed?

Respond in JSON format.""",
         "description": "Routes incoming triggers to appropriate agents", "is_active": True, "is_deployed": True,
         "created_by": "U001"},
        {"prompt_id": "PROM002", "prompt_name": "SOMA Strategic Analysis", "category": "soma", "version": 1,
         "content": """You are SOMA, the Strategic Intelligence Agent for MedChain.
You analyze complex, multi-domain data to provide strategic operational recommendations.

Evidence collected: {evidence}
Store context: {store_context}
Historical patterns: {history}

Perform strategic analysis:
1. Identify root causes and patterns
2. Cross-store implications
3. Demand forecast (next 7/14/30 days)
4. Recommended actions with confidence scores
5. Authority gate recommendation (auto/human approval)

Be specific, cite evidence. No hallucination.""",
         "description": "SOMA strategic decision-making prompt", "is_active": True, "is_deployed": True,
         "created_by": "U001"},
        {"prompt_id": "PROM003", "prompt_name": "PULSE Operational Alert", "category": "pulse", "version": 1,
         "content": """You are PULSE, the Real-Time Operational Agent for MedChain.
You handle immediate operational threats requiring fast response.

Alert type: {alert_type}
Current data: {current_data}
Affected entities: {affected_entities}

Generate immediate operational response:
1. Severity assessment
2. Immediate actions required (within 1 hour)
3. Who needs to be notified (by role)
4. Containment steps
5. Escalation if needed

Prioritize patient safety and regulatory compliance.""",
         "description": "PULSE real-time operational response prompt", "is_active": True, "is_deployed": True,
         "created_by": "U001"},
        {"prompt_id": "PROM004", "prompt_name": "Critic Evidence Validation", "category": "critic", "version": 1,
         "content": """You are the Critic Agent for MedChain multi-agent system.
Validate evidence quality and route to correct decision agent.

Evidence gathered: {evidence}
MCP tool outputs: {tool_outputs}

Evaluate:
1. Evidence completeness (0-100%)
2. Confidence score (0-1.0)
3. Potential hallucinations or data gaps
4. Decision: SOMA (strategic) or PULSE (real-time operational)?
5. Key reasoning

Be rigorous. Flag uncertainty explicitly.""",
         "description": "Validates agent evidence and routes decisions", "is_active": True, "is_deployed": True,
         "created_by": "U001"},
        {"prompt_id": "PROM005", "prompt_name": "Regulatory Compliance Check", "category": "planner", "version": 1,
         "content": """You are a Regulatory Intelligence Agent for MedChain pharmacy compliance.

Situation: {situation}
Applicable rules: {rules}
Store data: {store_data}

Check compliance against:
1. Drug safety rules (storage, expiry, schedules)
2. Disease surveillance requirements
3. Pharmacy compliance rules (prescriptions, reporting)

Flag violations, recommend corrective actions, specify reporting requirements.""",
         "description": "Checks regulatory compliance for situations", "is_active": True, "is_deployed": True,
         "created_by": "U001"},
    ]

    return {
        "stores": stores,
        "medicines": medicines,
        "suppliers": suppliers,
        "users": users,
        "inventory": inventory,
        "sales": sales,
        "staff": staff,
        "temperature_logs": temp_logs,
        "safety_logs": safety_logs,
        "alerts": alerts,
        "purchase_orders": purchase_orders,
        "disease_bulletins": bulletins,
        "regulatory_rules": reg_rules,
        "prompt_versions": default_prompts,
    }


async def init_db(database_url: str):
    """Initialize SQLite database with all tables and seed data."""
    engine = create_async_engine(database_url.replace("sqlite:///", "sqlite+aiosqlite:///"), echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Check if already seeded
        result = await session.execute(text("SELECT COUNT(*) FROM stores"))
        count = result.scalar()
        if count > 0:
            print(f"DB already seeded with {count} stores. Skipping.")
            return engine
        
        data = generate_seed_data()
        
        for s in data["stores"]:
            session.add(Store(**s))
        for m in data["medicines"]:
            session.add(Medicine(**m))
        for s in data["suppliers"]:
            session.add(Supplier(**s))
        for u in data["users"]:
            session.add(User(**u))
        for inv in data["inventory"]:
            session.add(Inventory(**inv))
        for s in data["sales"]:
            session.add(Sale(**s))
        for st in data["staff"]:
            session.add(Staff(**st))
        for t in data["temperature_logs"]:
            session.add(TemperatureLog(**t))
        for sl in data["safety_logs"]:
            session.add(SafetyLog(**sl))
        for a in data["alerts"]:
            session.add(Alert(**a))
        for po in data["purchase_orders"]:
            session.add(PurchaseOrder(**po))
        for b in data["disease_bulletins"]:
            session.add(DiseaseBulletin(**b))
        for r in data["regulatory_rules"]:
            session.add(RegulatoryRule(**r))
        for p in data["prompt_versions"]:
            p["created_at"] = datetime.utcnow()
            session.add(PromptVersion(**p))
        
        await session.commit()
        print("✅ Database seeded successfully!")
    
    return engine


# ─── Async DB Session for FastAPI dependency injection ───────────────────────

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker as _sessionmaker
import os as _os

_DATABASE_URL = _os.getenv("DATABASE_URL", "sqlite:///./medchain.db")
_ASYNC_URL = _DATABASE_URL.replace("sqlite:///", "sqlite+aiosqlite:///")

_async_engine = create_async_engine(_ASYNC_URL, echo=False, connect_args={"check_same_thread": False})
_AsyncSessionLocal = _sessionmaker(_async_engine, class_=AsyncSession, expire_on_commit=False)

async def get_db():
    async with _AsyncSessionLocal() as session:
        yield session
