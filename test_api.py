import os
from fastapi.testclient import TestClient

def test_api_persistence_and_simulation(tmp_path, monkeypatch):
    dbfile = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_PATH", str(dbfile))
    import importlib, app as module
    module.DB_PATH = str(dbfile)
    module.init_db()
    client = TestClient(module.app)
    payload = {"name":"Test School","area":"Test Area","students":100,
               "rssi":-80,"snr":12,"bandwidth":5,"latency":180,"packet_loss":8}
    r = client.post("/api/sites", json=payload)
    assert r.status_code == 201
    school = r.json()
    assert 0 <= school["score"] <= 100
    assert client.get("/api/sites").json()[0]["id"] == school["id"]
    sim = client.post(f"/api/sites/{school['id']}/simulate", json={"upgrade":"backhaul"})
    assert sim.status_code == 200
    assert sim.json()["simulation_id"] > 0
    assert len(client.get("/api/simulations").json()) == 1

def test_invalid_input_returns_422():
    from fastapi.testclient import TestClient
    import app as module
    client = TestClient(module.app)
    r = client.post("/api/sites", json={"name":"X","students":-2})
    assert r.status_code == 422
