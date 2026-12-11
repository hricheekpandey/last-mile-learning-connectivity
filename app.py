from __future__ import annotations
import os, sqlite3
from contextlib import closing
from datetime import datetime, timezone
from typing import Literal
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

DB_PATH = os.getenv("DATABASE_PATH", "connectivity.db")
DEFAULT_WEIGHTS = {"rssi": 20, "snr": 15, "bandwidth": 25, "latency": 15, "packet_loss": 25}

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with closing(db()) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS sites (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, area TEXT NOT NULL,
            students INTEGER NOT NULL, rssi REAL NOT NULL, snr REAL NOT NULL,
            bandwidth REAL NOT NULL, latency REAL NOT NULL, packet_loss REAL NOT NULL,
            score INTEGER NOT NULL, main_issue TEXT NOT NULL, recommendation TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        con.execute("""CREATE TABLE IF NOT EXISTS simulations (
            id INTEGER PRIMARY KEY AUTOINCREMENT, site_id INTEGER NOT NULL,
            upgrade TEXT NOT NULL, before_score INTEGER NOT NULL, after_score INTEGER NOT NULL,
            created_at TEXT NOT NULL, FOREIGN KEY(site_id) REFERENCES sites(id))""")
        con.commit()

class SiteInput(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    area: str = Field(default="Unspecified", min_length=2, max_length=100)
    students: int = Field(ge=1, le=100000)
    rssi: float = Field(ge=-120, le=-30)
    snr: float = Field(ge=-10, le=60)
    bandwidth: float = Field(gt=0, le=10000)
    latency: float = Field(ge=0, le=5000)
    packet_loss: float = Field(ge=0, le=100)

    @field_validator("name", "area")
    @classmethod
    def clean_text(cls, v):
        return v.strip()

class SimulationInput(BaseModel):
    upgrade: Literal["access_point", "backhaul"]
    weights: dict[str, float] | None = None

def clamp(x): return max(0.0, min(100.0, x))

def metric_scores(s):
    return {
        "rssi": clamp((s["rssi"] + 100) / 50 * 100),
        "snr": clamp(s["snr"] / 30 * 100),
        "bandwidth": clamp(s["bandwidth"] / 50 * 100),
        "latency": clamp((300 - s["latency"]) / 280 * 100),
        "packet_loss": clamp((20 - s["packet_loss"]) / 20 * 100),
    }

def validate_weights(weights):
    w = weights or DEFAULT_WEIGHTS
    if set(w) != set(DEFAULT_WEIGHTS):
        raise HTTPException(422, "Weights must contain rssi, snr, bandwidth, latency and packet_loss.")
    if any(not isinstance(v, (int, float)) or v < 0 or v > 100 for v in w.values()):
        raise HTTPException(422, "Each weight must be between 0 and 100.")
    if abs(sum(w.values()) - 100) > 0.01:
        raise HTTPException(422, "Weights must add up to exactly 100.")
    return w

def calculate(s, weights=None):
    w = validate_weights(weights)
    parts = metric_scores(s)
    score = round(sum(parts[k] * w[k] / 100 for k in parts))
    issue = min(parts, key=parts.get)
    labels = {"rssi":"Weak signal", "snr":"Low signal quality (SNR)",
              "bandwidth":"Limited bandwidth", "latency":"High latency",
              "packet_loss":"Packet loss"}
    recs = {"rssi":"Improve wireless coverage with an access point or antenna repositioning.",
            "snr":"Investigate interference and improve local signal quality.",
            "bandwidth":"Upgrade the backhaul capacity or service plan.",
            "latency":"Improve upstream routing and backhaul capacity.",
            "packet_loss":"Inspect cabling, interference, congestion and network equipment."}
    return score, labels[issue], recs[issue], parts

def row_to_dict(r):
    d = dict(r)
    d["created_at"] = d["created_at"]
    return d

app = FastAPI(title="Last-Mile Learning Connectivity Planner", version="1.0.0",
              description="Connectivity readiness scoring, school registry and upgrade simulation API.")
app.mount("/static", StaticFiles(directory="static"), name="static")

DEMO_SITES = [
    ("Govt. School A", "Rural North", 520, -88, 7, 3, 240, 12),
    ("Learning Centre B", "Rural East", 380, -72, 15, 8, 120, 5),
    ("Govt. School C", "Hill Region", 450, -92, 4, 2, 280, 18),
    ("School D", "Rural South", 610, -65, 24, 18, 65, 2),
    ("Learning Centre E", "Remote West", 290, -83, 9, 4, 210, 10),
    ("Govt. School F", "Rural Central", 720, -76, 12, 6, 180, 8),
    ("School G", "Semi-urban", 540, -58, 27, 35, 35, 1),
    ("Learning Centre H", "Hill Region", 260, -90, 5, 2, 260, 16),
    ("Govt. School I", "Rural East", 400, -70, 18, 12, 90, 4),
    ("School J", "Remote North", 350, -80, 10, 5, 195, 9),
    ("Learning Centre K", "Rural South", 170, -62, 25, 25, 45, 1),
    ("Govt. School L", "Rural West", 90, -86, 8, 3, 230, 13),
]

@app.on_event("startup")
def startup():
    init_db()
    # Automatically populate the first-run database with fictional demo schools.
    with closing(db()) as con:
        count = con.execute("SELECT COUNT(*) FROM sites").fetchone()[0]
        if count == 0:
            now = datetime.now(timezone.utc).isoformat()
            for name, area, students, rssi, snr, bandwidth, latency, packet_loss in DEMO_SITES:
                site = {"name": name, "area": area, "students": students, "rssi": rssi,
                        "snr": snr, "bandwidth": bandwidth, "latency": latency,
                        "packet_loss": packet_loss}
                score, issue, recommendation, _ = calculate(site)
                con.execute(
                    """INSERT INTO sites
                    (name,area,students,rssi,snr,bandwidth,latency,packet_loss,score,main_issue,recommendation,created_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (name,area,students,rssi,snr,bandwidth,latency,packet_loss,
                     score,issue,recommendation,now)
                )
            con.commit()

@app.get("/")
def home():
    return FileResponse("static/index.html")

@app.get("/api/health")
def health():
    return {"status":"ok", "database":"sqlite", "timestamp":datetime.now(timezone.utc).isoformat()}

@app.get("/api/sites")
def list_sites():
    with closing(db()) as con:
        rows = con.execute("SELECT * FROM sites ORDER BY score ASC, students DESC").fetchall()
    return [row_to_dict(r) for r in rows]

@app.post("/api/sites", status_code=201)
def create_site(payload: SiteInput):
    s = payload.model_dump()
    score, issue, rec, _ = calculate(s)
    now = datetime.now(timezone.utc).isoformat()
    with closing(db()) as con:
        cur = con.execute("""INSERT INTO sites
            (name,area,students,rssi,snr,bandwidth,latency,packet_loss,score,main_issue,recommendation,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (s["name"],s["area"],s["students"],s["rssi"],s["snr"],s["bandwidth"],s["latency"],
             s["packet_loss"],score,issue,rec,now))
        con.commit()
        row = con.execute("SELECT * FROM sites WHERE id=?", (cur.lastrowid,)).fetchone()
    return row_to_dict(row)

@app.delete("/api/sites/{site_id}")
def delete_site(site_id: int):
    with closing(db()) as con:
        cur = con.execute("DELETE FROM sites WHERE id=?", (site_id,))
        con.execute("DELETE FROM simulations WHERE site_id=?", (site_id,))
        con.commit()
    if cur.rowcount == 0:
        raise HTTPException(404, "School not found.")
    return {"deleted":site_id}

@app.post("/api/sites/{site_id}/simulate")
def simulate(site_id: int, payload: SimulationInput):
    weights = validate_weights(payload.weights)
    with closing(db()) as con:
        row = con.execute("SELECT * FROM sites WHERE id=?", (site_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "School not found.")
        s = dict(row)
        before = calculate(s, weights)[0]
        upgraded = dict(s)
        if payload.upgrade == "access_point":
            upgraded["rssi"] = min(-45, s["rssi"] + 22)
            upgraded["snr"] = min(30, s["snr"] + 9)
            upgraded["packet_loss"] = max(0, s["packet_loss"] - 3)
            explanation = "Illustrative model: stronger local coverage, better SNR and modest packet-loss reduction."
        else:
            upgraded["bandwidth"] = min(10000, s["bandwidth"] * 2.8)
            upgraded["latency"] = max(20, s["latency"] * .48)
            upgraded["packet_loss"] = max(0, s["packet_loss"] - 5)
            explanation = "Illustrative model: higher backhaul capacity, lower latency and reduced packet loss."
        after = calculate(upgraded, weights)[0]
        now = datetime.now(timezone.utc).isoformat()
        cur = con.execute("""INSERT INTO simulations(site_id,upgrade,before_score,after_score,created_at)
                             VALUES(?,?,?,?,?)""", (site_id,payload.upgrade,before,after,now))
        con.commit()
        sim_id = cur.lastrowid
    return {"simulation_id":sim_id,"site_id":site_id,"upgrade":payload.upgrade,
            "before_score":before,"after_score":after,"gain":after-before,
            "explanation":explanation,"created_at":now}

@app.get("/api/simulations")
def list_simulations():
    with closing(db()) as con:
        rows = con.execute("""SELECT simulations.*, sites.name AS site_name FROM simulations
                              JOIN sites ON sites.id=simulations.site_id ORDER BY simulations.id DESC""").fetchall()
    return [dict(r) for r in rows]

@app.post("/api/score")
def score_input(payload: SiteInput):
    s = payload.model_dump()
    score, issue, rec, parts = calculate(s)
    return {"score":score,"main_issue":issue,"recommendation":rec,"metric_scores":parts}
