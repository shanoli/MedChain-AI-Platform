"""
MedChain MCP Servers - 5 FastMCP servers
Each exposes @mcp.tool() endpoints for agent tool calling
"""
import asyncio
import json
import random
from datetime import datetime, timedelta, date
from typing import Optional
import fastmcp
from fastmcp import FastMCP

# ─── Cold Chain MCP (port 8001) ──────────────────────────────────────────────

cold_chain_mcp = FastMCP("ColdChainMCP")

@cold_chain_mcp.tool()
async def temperature_logs(store_id: str, hours: int = 24) -> dict:
    """Get temperature readings for cold storage units in a store for past N hours."""
    now = datetime.now()
    logs = []
    base_temp = {"S101": 3.2, "S102": 2.8, "S103": 3.5}.get(store_id, 3.0)
    
    for h in range(hours, 0, -1):
        ts = now - timedelta(hours=h)
        # Simulate breach in S101 between hours 10-14
        if store_id == "S101" and 10 <= h <= 14:
            temp = 9.5 + random.uniform(0, 1.5)
        else:
            temp = base_temp + random.uniform(-0.5, 0.8)
        
        logs.append({
            "timestamp": ts.isoformat(),
            "store_id": store_id,
            "sensor_id": "SENSOR01",
            "temperature_celsius": round(temp, 2),
            "within_range": 2.0 <= temp <= 8.0,
        })
    
    avg_temp = sum(l["temperature_celsius"] for l in logs) / len(logs)
    breaches = [l for l in logs if not l["within_range"]]
    
    return {
        "store_id": store_id,
        "period_hours": hours,
        "total_readings": len(logs),
        "average_temp": round(avg_temp, 2),
        "breach_count": len(breaches),
        "latest_temp": logs[-1]["temperature_celsius"] if logs else None,
        "logs": logs[-12:],  # Return last 12 readings
        "status": "breach_detected" if breaches else "normal",
    }

@cold_chain_mcp.tool()
async def fridge_health(store_id: str) -> dict:
    """Get current fridge health status for a store."""
    # S101 has a compromised fridge
    if store_id == "S101":
        return {
            "store_id": store_id,
            "fridge_id": "FRIDGE01",
            "current_temp": 9.8,
            "target_range": "2-8°C",
            "status": "critical_breach",
            "last_maintenance": (date.today() - timedelta(days=45)).isoformat(),
            "affected_medicines": ["MED103", "MED113"],
            "risk_level": "HIGH",
            "recommended_action": "Immediate transfer of cold-chain medicines to backup storage",
        }
    return {
        "store_id": store_id,
        "fridge_id": "FRIDGE01",
        "current_temp": round(3.0 + random.uniform(-0.5, 1.0), 2),
        "target_range": "2-8°C",
        "status": "normal",
        "last_maintenance": (date.today() - timedelta(days=random.randint(10, 60))).isoformat(),
        "affected_medicines": [],
        "risk_level": "LOW",
        "recommended_action": "Continue monitoring",
    }

@cold_chain_mcp.tool()
async def cold_chain_breach(store_id: str) -> dict:
    """Detect active cold chain breaches and affected batches."""
    if store_id == "S101":
        return {
            "breach_detected": True,
            "store_id": store_id,
            "sensor_id": "SENSOR02",
            "breach_start": (datetime.now() - timedelta(hours=6)).isoformat(),
            "max_temp_recorded": 10.2,
            "affected_batches": [
                {"medicine_id": "MED103", "batch": "B401", "quantity": 10, "expiry": "2026-07-01",
                 "recommended_action": "Quarantine pending compliance review"},
            ],
            "compliance_notification_required": True,
            "cdsco_reportable": False,
        }
    return {
        "breach_detected": False,
        "store_id": store_id,
        "status": "All cold chain storage within acceptable range",
        "last_checked": datetime.now().isoformat(),
    }


# ─── Inventory MCP (port 8002) ────────────────────────────────────────────────

inventory_mcp = FastMCP("InventoryMCP")

@inventory_mcp.tool()
async def store_inventory(store_id: str, medicine_id: Optional[str] = None) -> dict:
    """Get current inventory levels for a store, optionally filtered by medicine."""
    # Simulated inventory levels reflecting seeded data
    # Medicine mapping for names
    MED_NAMES = {
        "MED101": "Crocin 500",
        "MED102": "Amoxicillin 250",
        "MED103": "Insulin Glargine",
        "MED104": "Paracetamol Syrup",
        "MED105": "Azithromycin 500",
        "MED106": "Amoxicillin 500",
    }

    base_inventory = {
        "S101": [
            {"medicine_id": "MED101", "medicine_name": "Crocin 500", "quantity": 120, "threshold": 30, "expiry": "2027-05-01", "status": "ok"},
            {"medicine_id": "MED102", "medicine_name": "Amoxicillin 250", "quantity": 8, "threshold": 40, "expiry": "2026-04-10", "status": "critical_low"},
            {"medicine_id": "MED103", "medicine_name": "Insulin Glargine", "quantity": 10, "threshold": 8, "expiry": "2026-07-01", "status": "ok"},
            {"medicine_id": "MED104", "medicine_name": "Paracetamol Syrup", "quantity": 85, "threshold": 20, "expiry": "2026-08-12", "status": "ok"},
        ],
        "S102": [
            {"medicine_id": "MED102", "medicine_name": "Amoxicillin 250", "quantity": 45, "threshold": 25, "expiry": "2026-09-15", "status": "ok"},
            {"medicine_id": "MED103", "medicine_name": "Insulin Glargine", "quantity": 15, "threshold": 8, "expiry": "2026-04-01", "status": "expiry_warning"},
            {"medicine_id": "MED105", "medicine_name": "Azithromycin 500", "quantity": 32, "threshold": 20, "expiry": "2027-01-01", "status": "ok"},
            {"medicine_id": "MED106", "medicine_name": "Amoxicillin 500", "quantity": 15, "threshold": 20, "expiry": "2026-11-20", "status": "ok"},
        ],
        "S103": [
            {"medicine_id": "MED101", "medicine_name": "Crocin 500", "quantity": 250, "threshold": 30, "expiry": "2027-03-01", "status": "overstock"},
            {"medicine_id": "MED104", "medicine_name": "Paracetamol Syrup", "quantity": 50, "threshold": 20, "expiry": "2026-08-12", "status": "ok"},
            {"medicine_id": "MED106", "medicine_name": "Amoxicillin 500", "quantity": 25, "threshold": 20, "expiry": "2026-11-20", "status": "ok"},
        ],
        "S105": [
            {"medicine_id": "MED101", "medicine_name": "Crocin 500", "quantity": 40, "threshold": 30, "expiry": "2027-05-01", "status": "ok"},
            {"medicine_id": "MED106", "medicine_name": "Amoxicillin 500", "quantity": 300, "threshold": 50, "expiry": "2027-02-15", "status": "overstock"},
            {"medicine_id": "MED103", "medicine_name": "Insulin Glargine", "quantity": 22, "threshold": 8, "expiry": "2026-12-01", "status": "ok"},
        ]
    }
    
    store_inv = base_inventory.get(store_id, [
        {"medicine_id": f"MED10{i}", "medicine_name": MED_NAMES.get(f"MED10{i}", f"Medicine {i}"), "quantity": random.randint(20, 100), "threshold": 20, "status": "ok"}
        for i in range(1, 6)
    ])
    
    if medicine_id:
        store_inv = [i for i in store_inv if i.get("medicine_id") == medicine_id]
    
    total_value = sum(i.get("quantity", 0) * random.randint(25, 850) for i in store_inv)
    
    return {
        "store_id": store_id,
        "total_skus": len(store_inv),
        "items": store_inv,
        "alerts": {
            "critical_low": [i for i in store_inv if i.get("status") == "critical_low"],
            "expiry_warning": [i for i in store_inv if i.get("status") == "expiry_warning"],
            "overstock": [i for i in store_inv if i.get("status") == "overstock"],
        },
        "total_inventory_value_inr": total_value,
        "last_updated": datetime.now().isoformat(),
    }

@inventory_mcp.tool()
async def expiring_batches(store_id: str, within_days: int = 90) -> dict:
    """Get medicine batches expiring within N days for a store."""
    today = date.today()
    cutoff = today + timedelta(days=within_days)
    
    expiring = []
    if store_id == "S102":
        expiring.append({
            "inventory_id": "INV3", "medicine_id": "MED103", "medicine_name": "Insulin Glargine",
            "batch": "B401", "quantity": 15,
            "expiry_date": (today + timedelta(days=30)).isoformat(),
            "days_to_expiry": 30,
            "action_recommended": "Priority sale or inter-store transfer",
            "compliance_risk": "Medium",
        })
    
    # Add generic expiring items
    for i in range(random.randint(0, 3)):
        days = random.randint(15, within_days)
        expiring.append({
            "inventory_id": f"INV{random.randint(10, 99)}",
            "medicine_id": f"MED10{random.randint(1, 5)}",
            "medicine_name": random.choice(["Paracetamol Syrup", "Cetirizine 10", "Omeprazole 20"]),
            "batch": f"B{random.randint(100, 999)}",
            "quantity": random.randint(5, 50),
            "expiry_date": (today + timedelta(days=days)).isoformat(),
            "days_to_expiry": days,
            "action_recommended": "Prioritize sales" if days > 30 else "Quarantine if unsold",
            "compliance_risk": "High" if days < 30 else "Medium",
        })
    
    return {
        "store_id": store_id,
        "within_days": within_days,
        "total_expiring": len(expiring),
        "high_risk": len([e for e in expiring if e["days_to_expiry"] < 30]),
        "items": sorted(expiring, key=lambda x: x["days_to_expiry"]),
    }

@inventory_mcp.tool()
async def stockout_risk(store_id: str) -> dict:
    """Calculate stockout risk for medicines in a store based on sales velocity."""
    at_risk = []
    if store_id == "S101":
        at_risk.append({
            "medicine_id": "MED102",
            "medicine_name": "Amoxicillin 250",
            "current_stock": 8,
            "daily_avg_sales": 4.2,
            "days_of_stock_remaining": 1.9,
            "reorder_threshold": 40,
            "risk_level": "CRITICAL",
            "recommended_reorder_qty": 100,
            "nearest_surplus_store": "S102",
            "surplus_qty_at_nearest": 45,
        })
    
    # Add some moderate risk items
    at_risk.append({
        "medicine_id": "MED103",
        "medicine_name": "Insulin Glargine",
        "current_stock": 10,
        "daily_avg_sales": 1.8,
        "days_of_stock_remaining": 5.6,
        "reorder_threshold": 8,
        "risk_level": "LOW",
        "recommended_reorder_qty": 20,
        "nearest_surplus_store": None,
    })
    
    return {
        "store_id": store_id,
        "at_risk_count": len(at_risk),
        "critical_count": len([r for r in at_risk if r["risk_level"] == "CRITICAL"]),
        "items": at_risk,
        "recommendation": "Immediate reorder required for critical items" if any(r["risk_level"] == "CRITICAL" for r in at_risk) else "Monitor",
    }


# ─── Epidemiology MCP (port 8003) ────────────────────────────────────────────

epidemiology_mcp = FastMCP("EpidemiologyMCP")

@epidemiology_mcp.tool()
async def disease_bulletin(region: Optional[str] = None) -> dict:
    """Get active disease bulletins affecting pharmacy demand."""
    bulletins = [
        {"bulletin_id": "BUL001", "disease": "Seasonal Influenza", "region": "Maharashtra",
         "severity": "Moderate", "demand_impact": "+35%", "peak_expected": "Mar 15-30",
         "affected_medicines": ["Crocin 500", "Paracetamol Syrup", "Cetirizine 10"],
         "source": "ICMR", "published": datetime.now().date().isoformat()},
        {"bulletin_id": "BUL002", "disease": "Dengue Cluster", "region": "Delhi",
         "severity": "High", "demand_impact": "+60%", "peak_expected": "Immediate",
         "affected_medicines": ["Crocin 500", "Paracetamol Syrup", "Dolo 650"],
         "source": "MOHFW", "published": (datetime.now() - timedelta(days=1)).date().isoformat()},
        {"bulletin_id": "BUL003", "disease": "Antibiotic Resistance Advisory", "region": "National",
         "severity": "High", "demand_impact": "Stricter prescription controls",
         "affected_medicines": ["Amoxicillin 250", "Azithromycin 500"],
         "source": "CDSCO", "compliance_action": "Prescription verification mandatory",
         "published": datetime.now().date().isoformat()},
    ]
    
    if region:
        bulletins = [b for b in bulletins if b["region"] == region or b["region"] == "National"]
    
    return {
        "total_active_bulletins": len(bulletins),
        "high_severity_count": len([b for b in bulletins if b["severity"] == "High"]),
        "bulletins": bulletins,
        "last_updated": datetime.now().isoformat(),
    }

@epidemiology_mcp.tool()
async def outbreak_alerts(region: str) -> dict:
    """Get specific outbreak alerts for a region with demand forecasting."""
    region_data = {
        "Maharashtra": {
            "active_outbreaks": ["Seasonal Influenza"],
            "risk_level": "Medium",
            "demand_surge_medicines": {
                "Crocin 500": 1.35, "Paracetamol Syrup": 1.40,
                "Cetirizine 10": 1.25, "Amoxicillin 250": 1.20,
            },
            "forecast_weeks": 3,
        },
        "Delhi": {
            "active_outbreaks": ["Dengue Cluster"],
            "risk_level": "High",
            "demand_surge_medicines": {
                "Crocin 500": 1.60, "Dolo 650": 1.65,
                "Paracetamol Syrup": 1.55,
            },
            "forecast_weeks": 2,
        },
    }
    
    data = region_data.get(region, {
        "active_outbreaks": [],
        "risk_level": "Low",
        "demand_surge_medicines": {},
        "forecast_weeks": 0,
    })
    
    return {
        "region": region,
        "outbreak_data": data,
        "recommended_stock_increase": {
            med: f"{round((mult - 1) * 100)}%" for med, mult in data.get("demand_surge_medicines", {}).items()
        },
        "timestamp": datetime.now().isoformat(),
    }

@epidemiology_mcp.tool()
async def regional_case_trends(region: str, days: int = 14) -> dict:
    """Get case trend data for regional disease surveillance."""
    base = random.randint(5, 50)
    trend = []
    for i in range(days, 0, -1):
        d = date.today() - timedelta(days=i)
        cases = max(0, base + random.randint(-5, 15) + (20 if i < 5 else 0))
        trend.append({"date": d.isoformat(), "new_cases": cases, "cumulative": base * (days - i + 1)})
    
    return {
        "region": region,
        "disease": "Seasonal Influenza" if region == "Maharashtra" else "Dengue" if region == "Delhi" else "General Surveillance",
        "trend": trend,
        "trend_direction": "increasing",
        "peak_day": trend[-1]["date"],
        "r_value": round(1.2 + random.uniform(-0.2, 0.5), 2),
    }


# ─── Workforce MCP (port 8004) ────────────────────────────────────────────────

workforce_mcp = FastMCP("WorkforceMCP")

@workforce_mcp.tool()
async def staff_availability(store_id: str) -> dict:
    """Get current staff availability for a store."""
    staff_map = {
        "S101": [
            {"staff_id": "ST101", "name": "Rakesh Sharma", "role": "Pharmacist", "on_duty": True, "shift": "9-17"},
            {"staff_id": "ST103", "name": "Amit Singh", "role": "Store Manager", "on_duty": True, "shift": "9-18"},
        ],
        "S102": [
            {"staff_id": "ST102", "name": "Priya Nair", "role": "Pharmacist", "on_duty": True, "shift": "12-20"},
            {"staff_id": "ST104", "name": "Ravi Kumar", "role": "Store Manager", "on_duty": False, "shift": "9-18", "reason": "Sick leave"},
        ],
    }
    
    staff = staff_map.get(store_id, [
        {"staff_id": f"ST2{i}", "name": f"Staff {i}", "role": "Pharmacist", "on_duty": True, "shift": "9-17"}
        for i in range(2)
    ])
    
    on_duty = [s for s in staff if s["on_duty"]]
    
    return {
        "store_id": store_id,
        "total_staff": len(staff),
        "on_duty": len(on_duty),
        "absent": len(staff) - len(on_duty),
        "pharmacists_on_duty": len([s for s in on_duty if s["role"] == "Pharmacist"]),
        "coverage_status": "adequate" if len(on_duty) >= len(staff) * 0.6 else "understaffed",
        "staff": staff,
        "workload_index": round(random.uniform(0.5, 0.95), 2),
    }

@workforce_mcp.tool()
async def shift_schedule(store_id: str, date_str: Optional[str] = None) -> dict:
    """Get shift schedule for a store."""
    target_date = date_str or date.today().isoformat()
    return {
        "store_id": store_id,
        "date": target_date,
        "morning_shift": {
            "time": "09:00-17:00",
            "staff": [{"name": "Rakesh Sharma", "role": "Pharmacist"}, {"name": "Kavya Reddy", "role": "Manager"}],
            "coverage": "adequate",
        },
        "evening_shift": {
            "time": "13:00-21:00",
            "staff": [{"name": "Anita Patel", "role": "Pharmacist"}],
            "coverage": "minimal",
        },
        "gaps": ["Evening pharmacist backup not scheduled"],
        "recommendation": "Add one pharmacist for evening shift coverage",
    }

@workforce_mcp.tool()
async def workload_index(store_id: str) -> dict:
    """Calculate current workload index for a store."""
    sales_per_hour = random.randint(8, 35)
    queue_time = round(random.uniform(2, 18), 1)
    index = min(1.0, sales_per_hour / 30)
    
    return {
        "store_id": store_id,
        "workload_index": round(index, 2),
        "avg_sales_per_hour": sales_per_hour,
        "avg_queue_time_minutes": queue_time,
        "stress_level": "high" if index > 0.8 else "medium" if index > 0.5 else "low",
        "recommended_action": "Add staff" if index > 0.85 else "Monitor",
        "timestamp": datetime.now().isoformat(),
    }


# ─── Supply Chain MCP (port 8005) ─────────────────────────────────────────────

supply_chain_mcp = FastMCP("SupplyChainMCP")

@supply_chain_mcp.tool()
async def supplier_performance(supplier_id: Optional[str] = None) -> dict:
    """Get supplier performance metrics."""
    suppliers = [
        {"supplier_id": "SUP101", "name": "Apollo Distributor", "rating": 4.5,
         "on_time_delivery_pct": 96, "avg_delay_days": 0.2, "quality_score": 4.6,
         "total_orders_30d": 12, "status": "reliable"},
        {"supplier_id": "SUP102", "name": "MedSupply Pvt Ltd", "rating": 4.0,
         "on_time_delivery_pct": 78, "avg_delay_days": 1.8, "quality_score": 3.9,
         "total_orders_30d": 8, "status": "moderate_risk", "recent_delays": 3},
        {"supplier_id": "SUP103", "name": "ColdPharma Logistics", "rating": 4.8,
         "on_time_delivery_pct": 99, "avg_delay_days": 0.1, "quality_score": 4.9,
         "total_orders_30d": 6, "status": "excellent"},
        {"supplier_id": "SUP104", "name": "National Med Distributors", "rating": 3.8,
         "on_time_delivery_pct": 72, "avg_delay_days": 2.5, "quality_score": 3.7,
         "total_orders_30d": 5, "status": "at_risk", "recent_delays": 4},
    ]
    
    if supplier_id:
        suppliers = [s for s in suppliers if s["supplier_id"] == supplier_id]
    
    return {
        "suppliers": suppliers,
        "network_health": "moderate",
        "high_risk_suppliers": [s["name"] for s in suppliers if s["status"] == "at_risk"],
        "recommendation": "Consider diversifying away from high-risk suppliers",
    }

@supply_chain_mcp.tool()
async def delivery_delay(store_id: Optional[str] = None) -> dict:
    """Get active delivery delays for a store or all stores."""
    delays = [
        {"po_id": "PO1003", "store_id": "S104", "supplier": "MedSupply Pvt Ltd",
         "medicine": "Metformin 500", "ordered_qty": 200,
         "expected_date": date.today().isoformat(),
         "delay_days": 3, "status": "delayed",
         "impact": "Medium - stock at 35 units, threshold 30"},
        {"po_id": "PO2001", "store_id": "S108", "supplier": "National Med Distributors",
         "medicine": "Amoxicillin 250", "ordered_qty": 80,
         "expected_date": (date.today() - timedelta(days=2)).isoformat(),
         "delay_days": 5, "status": "critical_delay",
         "impact": "High - stock critically low"},
    ]
    
    if store_id:
        delays = [d for d in delays if d["store_id"] == store_id]
    
    return {
        "active_delays": len(delays),
        "critical_delays": len([d for d in delays if d["status"] == "critical_delay"]),
        "delays": delays,
        "total_delay_impact": "2 stores at stockout risk",
    }

@supply_chain_mcp.tool()
async def order_pipeline(store_id: Optional[str] = None) -> dict:
    """Get purchase order pipeline for a store or all stores."""
    orders = [
        {"po_id": "PO1001", "store_id": "S101", "medicine": "Amoxicillin 250",
         "quantity": 100, "supplier": "Apollo Distributor",
         "order_date": date.today().isoformat(),
         "expected_delivery": (date.today() + timedelta(days=3)).isoformat(),
         "status": "pending", "on_track": True},
        {"po_id": "PO1004", "store_id": "S105", "medicine": "Atorvastatin 10",
         "quantity": 50, "supplier": "Apollo Distributor",
         "order_date": (date.today() - timedelta(days=1)).isoformat(),
         "expected_delivery": (date.today() + timedelta(days=2)).isoformat(),
         "status": "in_transit", "on_track": True},
    ]
    
    if store_id:
        orders = [o for o in orders if o["store_id"] == store_id]
    
    return {
        "total_open_orders": len(orders),
        "pending": len([o for o in orders if o["status"] == "pending"]),
        "in_transit": len([o for o in orders if o["status"] == "in_transit"]),
        "orders": orders,
        "pipeline_value_inr": sum(random.randint(5000, 50000) for _ in orders),
    }


# ─── Run all MCP servers ──────────────────────────────────────────────────────

MCP_SERVERS = {
    "coldchain": cold_chain_mcp,
    "inventory": inventory_mcp,
    "epidemiology": epidemiology_mcp,
    "workforce": workforce_mcp,
    "supplychain": supply_chain_mcp,
}

if __name__ == "__main__":
    import sys
    server_name = sys.argv[1] if len(sys.argv) > 1 else "coldchain"
    port_map = {"coldchain": 8001, "inventory": 8002, "epidemiology": 8003, "workforce": 8004, "supplychain": 8005}
    server = MCP_SERVERS[server_name]
    server.run(transport="stdio")
