import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi.testclient import TestClient
from app.main import app

with TestClient(app) as client:
    print("--- Testing /health/ready ---")
    res = client.get("/health/ready")
    print(f"Status: {res.status_code}, Body: {res.json()}")
    assert res.status_code == 200

    print("\n--- Testing Auth Login (admin) ---")
    res = client.post("/api/v1/auth/login", json={"username": "admin", "password": "admin123"})
    print(f"Status: {res.status_code}")
    assert res.status_code == 200
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    print("\n--- Testing /analytics/summary ---")
    res = client.get("/api/v1/analytics/summary", headers=headers)
    print(f"Status: {res.status_code}")
    assert res.status_code == 200
    summary = res.json()
    print(f"Total grain received: {summary['total_grain_received_mt']} MT")
    print(f"Total ethanol produced: {summary['total_ethanol_produced_kl']} KL")
    print(f"Variable cost per KL: ₹{summary['average_cost_per_kl']}")

    print("\n--- Testing Goods Receipts List ---")
    res = client.get("/api/v1/receipts", headers=headers)
    print(f"Status: {res.status_code}, Count: {len(res.json())}")
    assert res.status_code == 200

    print("\n--- Testing Stock Balances ---")
    res = client.get("/api/v1/inventory/balances", headers=headers)
    print(f"Status: {res.status_code}, Balances: {len(res.json())}")
    assert res.status_code == 200

    print("\n--- Testing Audit Events ---")
    res = client.get("/api/v1/audit-events", headers=headers)
    print(f"Status: {res.status_code}, Count: {len(res.json())}")
    assert res.status_code == 200

    print("\nALL API ENDPOINTS FUNCTIONING WITH 100% SUCCESS!")
