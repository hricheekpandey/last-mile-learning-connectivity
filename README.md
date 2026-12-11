# Last-Mile Learning Connectivity Planner

A runnable full-stack prototype for ranking simulated schools by connectivity readiness, identifying network bottlenecks, and comparing infrastructure upgrades.

## Features

- Responsive dashboard with readiness metrics, ranked priorities and school registry.
- FastAPI backend performs scoring and upgrade simulations.
- SQLite database persistently stores school records and simulation history.
- Access-point and backhaul what-if simulations.
- Input validation and clear API errors.
- OpenAPI/Swagger documentation at `/docs`.
- Health endpoint at `/api/health`.

## Requirements

- Python 3.10+
- pip


## Deploy on Render

This repository includes a `render.yaml` Blueprint. In Render, create a new Blueprint from this GitHub repository and review the service settings. The web service uses:

- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app:app --host 0.0.0.0 --port $PORT`
- Health check: `/api/health`
- SQLite database path: `/var/data/connectivity.db` on a persistent disk.

The persistent disk may require a paid Render plan. If you deploy without a persistent disk, SQLite data can be lost when the service restarts or redeploys.

## Run locally

```bash
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows:
.venv\Scripts\activate

pip install -r requirements.txt
uvicorn app:app --reload
```

Open http://127.0.0.1:8000. The SQLite database `connectivity.db` is created automatically in the project directory and survives refreshes and server restarts.

To use another database file, set `DATABASE_PATH` before starting the server.

## Demo data

On the first server start, the app automatically inserts 12 fictional schools with complete network measurements. The dashboard therefore opens fully populated for a judging demo. Existing database records are preserved; demo rows are not inserted again once the database contains records. To initialise a separate empty database manually, you can also run `python seed.py`.

## Primary judging journey

1. Run the server and open the dashboard. The first run automatically displays 12 fictional schools with complete measurements.
2. Click **Add school**, enter measurements, and save.
3. Confirm that the score and primary bottleneck are returned by the API.
4. Refresh the browser. The saved school remains in the registry.
5. Select the school and run an **Access point** or **Backhaul upgrade** simulation.
6. Confirm before/after scores and the saved simulation history.
7. Restart the server and refresh. SQLite retains both records.

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | API/database health |
| GET | `/api/sites` | Retrieve all saved schools |
| POST | `/api/sites` | Validate, score and persist a school |
| DELETE | `/api/sites/{id}` | Delete a school and its simulation history |
| POST | `/api/sites/{id}/simulate` | Calculate and persist an upgrade simulation |
| GET | `/api/simulations` | Retrieve saved simulation history |
| POST | `/api/score` | Calculate a score without saving a record |
| GET | `/docs` | Interactive Swagger API docs |

Example create-site request:

```json
{
  "name": "Govt. School Demo",
  "area": "Rural North",
  "students": 320,
  "rssi": -82,
  "snr": 11,
  "bandwidth": 5,
  "latency": 180,
  "packet_loss": 8
}
```

Example simulation request:

```json
{"upgrade": "access_point"}
```

Use `"backhaul"` for the alternative. Optional weights must contain all five metric names and sum to exactly 100.

## Scoring model

Each metric is normalised to 0–100 and combined using the default weights:

| Metric | Weight | Normalisation |
|---|---:|---|
| RSSI | 20% | −100 dBm → 0; −50 dBm → 100 |
| SNR | 15% | 0 dB → 0; 30 dB → 100 |
| Bandwidth | 25% | 0 Mbps → 0; 50 Mbps → 100 |
| Latency | 15% | 300 ms → 0; 20 ms → 100 |
| Packet loss | 25% | 20% → 0; 0% → 100 |

Values are clamped to the 0–100 subscore range. Final score is rounded to the nearest integer. The lowest individual metric subscore determines the primary bottleneck. Student count is used separately for the learning-priority index:

`priority = round((100 - readiness_score) × students / 100)`

The access-point simulation increases RSSI and SNR and modestly reduces packet loss. The backhaul simulation increases bandwidth and reduces latency and packet loss. These are transparent illustrative assumptions, not measured engineering guarantees. Real deployments should use field measurements and engineering validation.

## Validation and error handling

Pydantic validates required fields, lengths, numeric ranges and allowed simulation types. Invalid requests return HTTP 422 with a useful message; missing school IDs return 404. The frontend displays API errors instead of silently accepting failed saves.

## Tests

```bash
pytest -q
```

All site data is fictional sample data. This is a planning prototype, not a live monitoring system.
