# MediTrace

**Medicine provenance and redistribution system with blockchain verification.**
DBMS mini-project (CD252IA), Dept. of CSE, RV College of Engineering: Advik Aggarwal (1RV24CS019), Akshat Kawaria (1RV24CS025).

MediTrace tracks every medicine batch from manufacturer to pharmacy, detects tampered, cloned or unknown
batches when a pack is scanned, and sends near-expiry stock to the nearest verified NGO or clinic before it is wasted.

| Store | Holds | Why |
|---|---|---|
| **MySQL 8** | 13 normalised (BCNF) tables: organisations, users, medicines, batches, stock, transfers, alerts, donations | transactional integrity, constraints, triggers, procedures, events |
| **MongoDB 7** | `scan_logs`, `prescriptions` (+ GridFS images), `organization_geo` (GeoJSON, 2dsphere) | high-volume logs, unstructured OCR data, geo queries |
| **Ethereum (Hardhat)** | `MediTraceRegistry` contract: batch SHA-256 fingerprints and `CustodyTransferred` events | tamper-evident, independently auditable custody |

## Features
- Two-step onboarding: sign up with only name, type, city and an admin account, then submit licence, address and a map location; a regulatory inspector verifies them. bcrypt passwords, JWT sessions, role- and org-type-based access.
- Medicine catalogue classified by drug schedule (`SCHEDULE_RULE` decides donation eligibility and minimum shelf life).
- Batch registration: SHA-256 fingerprint written on-chain; duplicate batch numbers are rejected by MySQL **and** by the contract. A QR code is generated for every batch.
- Custody transfer: signed by the sender's custody wallet; the contract and `sp_transfer_custody` both make sure only a current holder can send, and never more than it holds. Every stock change is written to an append-only audit table by triggers.
- Verification (QR camera or typed code, works without login): re-hashes the MySQL record and compares it with the chain → GENUINE / TAMPERED / DUPLICATE (cloned label) / UNKNOWN. Every scan goes to MongoDB, and anything other than GENUINE raises a counterfeit alert.
- Near-expiry: MySQL `EVENT` runs `sp_generate_expiry_alerts()` nightly (90/60/30 days). Pharmacies list eligible stock, NGOs raise requests, and matching ranks donors by distance with MongoDB `$geoNear`. `sp_match_redistribution` blocks Schedule H/H1/X drugs and stock with too little shelf life. Shipment is an on-chain custody transfer.
- Reports: 13 SQL and 5 MongoDB reports run from the UI with parameters, shown with their SQL / pipeline, exported to CSV or printed as PDF; scoped to the user's organisation.
- Waste-risk forecast: a linear trend over each stock line's last 30 days of net sales (from the audit trail) projected to expiry, with risk levels, recommendations and one-click auto-listing of donatable surplus.
- Prescription OCR (Tesseract + rapidfuzz) suggests the medicines it read and nearby pharmacy stock. Images and text are stored AES-256-GCM encrypted.
- Network map with real nearby hospitals, clinics, pharmacies/chemists, labs/blood banks and NGOs/seva trusts: starts at the browser's location (or any searched place), fetched live from OpenStreetMap (Overpass API), stored in MongoDB `osm_places` (2dsphere) and served with `$geoNear`; each area is cached for 24 h in `osm_fetches` (TTL index). A snapshot of 3,740 real places across Bengaluru ships in `database/mongo/osm_places_snapshot.json.gz` and is loaded on first use, so the map works even when the public Overpass servers are busy; saved places are shown at once and refreshed in the background. Fetch any other city with `python backend/fetch_osm_places.py --place "Mysuru" --radius-km 10`.
- In-browser DB terminal (inspector only): a live MySQL session in `mysql`-client format plus a read-only mongosh-style shell, with one-click buttons for the tamper demo. Server-level commands are blocked and every command is logged to MongoDB `console_log`. Turn off with `MEDITRACE_DEV_CONSOLE=0`.
- Role dashboards (Chart.js), provenance timelines, and the raw on-chain event view.

## Run it

### Option A: Docker (one command)
```bash
docker compose up --build
```
Then open http://localhost:5000. Demo data is created automatically on first start.

### Option B on Windows: one click
1. Install Python 3.11+ (tick "Add to PATH"), Node.js 20+, MySQL 8 and MongoDB 7 (both as Windows services), and Tesseract OCR.
2. Double-click **`start.bat`**. The first run asks for your MySQL root password (saved in `backend\.env`), installs packages and builds the UI. Every run starts the blockchain node, resets the demo data, starts the app and opens http://localhost:5000.
3. Double-click **`stop.bat`** to stop it.

### Option B: Local (manual)
Prerequisites: Python 3.11+, Node 20+, MySQL 8 (root password `root`, or set `MYSQL_ROOT_PASSWORD`), MongoDB 7, and Tesseract OCR (`apt install tesseract-ocr` / `brew install tesseract` / the Windows installer; on Windows set `TESSERACT_CMD` to the full path of `tesseract.exe` if it is not on PATH). All settings live in `backend/config.py` and can be overridden with environment variables or a `backend/.env` file.

```bash
# 1. blockchain node (keep running in its own terminal)
cd blockchain && npm install && npx hardhat node
```
Copy `backend/.env.example` to `backend/.env` and set `MYSQL_ROOT_PASSWORD` to your MySQL root password.

```bash
# 2. backend: creates the schema, deploys the contract and loads demo data
cd backend && pip install -r requirements.txt && python manage.py reset && python app.py
```
```bash
# 3. frontend (dev server on http://localhost:5173, proxies /api to Flask)
cd frontend && npm install && npm run dev
```
Or run `npm run build` once in `frontend/`, and Flask serves the UI on http://localhost:5000.

> The Hardhat node keeps its state in memory. If you restart it, run `python manage.py reset` again so MySQL, MongoDB and the chain stay consistent.

### Demo accounts (password `Meditrace@123`)
| User | Organisation | Try |
|---|---|---|
| `sunrise`, `medlife` | manufacturers | register medicines and batches, print QR codes, transfer to distributors |
| `karnamed`, `southstar` | distributors | transfer to pharmacies; verify `SP-PCM-2603` (tampered) |
| `careplus`, `wellcare`, `greencross` | pharmacies | inventory, dispense, expiry alerts, list for donation, ship donations |
| `seva`, `hope`, `asha` | NGOs / clinics | raise requests, auto-match nearest donors, confirm receipt, prescription OCR |
| `quickmeds` | pharmacy (pending) | details submitted, waiting for the inspector |
| `newleaf` | pharmacy (step 1 only) | signed up but hasn't submitted licence and location yet |
| `fastrx`, `jeevan`, `citycare` | recent sign-ups | review queue: one rejected (with reason), two waiting |
| `inspector` | regulator | notification bell + review queue (oldest request first), verify organisations, recall batches, resolve counterfeit alerts, network-wide view, DB terminal |

Public verification: http://localhost:5000/verify/SP-PCM-2601

## Deploy
Step-by-step Railway deployment (MySQL, MongoDB, chain node and app in one project): [docs/DEPLOY_RAILWAY.md](docs/DEPLOY_RAILWAY.md).

## Tests
With the stack running and freshly seeded (`python manage.py reset`):
```bash
cd backend && pip install pytest && python -m pytest -q tests
```
The 24 end-to-end checks cover every report for every role, report scoping and validation, the forecast, login, every role's dashboard, genuine/unknown/tampered/duplicate verification, over-quantity transfers, duplicate batches, unverified organisations, restricted-schedule donation and geo-ranked matching.

## Repository layout
```
backend/            Flask API (routes/, services.py, chain.py, security.py, validation.py, manage.py, seed.py)
blockchain/         Solidity contract (contracts/MediTraceRegistry.sol) + Hardhat config
database/mysql/     01_schema … 07_reference_data.sql (tables, views, triggers, procedures, event, roles)
database/mongo/     MongoDB shell scripts (collections, validators, indexes, sample queries)
frontend/           React + Vite UI
queries/            Component 4 test: SQL and NoSQL queries + runner that captures real outputs
docs/               Component documents and the final report (DOCX + PDF)
```
