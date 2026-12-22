# Deploying MediTrace on Railway (evaluator demo)

One Railway project with four services that talk over Railway's private network:

| Service | What | Built from |
|---|---|---|
| **MySQL** | relational data | Railway's MySQL template |
| **MongoDB** | scan logs, prescriptions, geo data | Railway's MongoDB template |
| **chain** | Hardhat blockchain node (in memory) | this repo, folder `blockchain/` |
| **app** | Flask API + React site | this repo, `backend/Dockerfile` (`railway.json`) |

Only **app** gets a public URL. The demo data is rebuilt automatically whenever the chain node starts fresh,
so every redeploy of **chain** gives the evaluator a clean demo.

Railway is a paid service: a new account gets a one-time trial credit, after which the Hobby plan applies.
Check the current prices at railway.com/pricing. Delete the project after your evaluation to stop charges.

---

## 1. Create the project and the databases

1. Sign in at **railway.com** with GitHub, then **New Project → Deploy from GitHub repo → `krigx123/MediTrace`**.
   Railway creates one service from the repo root; it reads `railway.json` and builds `backend/Dockerfile`.
   **Rename this service to `app`** (Settings → Service name). It will fail on its first build until
   step 3 is done; that's expected.
2. In the project canvas: **+ Create → Database → MySQL**. Keep the name **`MySQL`**.
3. **+ Create → Database → MongoDB**. Keep the name **`MongoDB`**.

## 2. Add the blockchain service

1. **+ Create → GitHub Repo → `krigx123/MediTrace`** again.
2. Rename the new service to **`chain`**.
3. Settings → **Source → Root Directory: `/blockchain`**. Railway then uses `blockchain/railway.json`
   and `blockchain/Dockerfile`.
4. No variables are needed: the node listens on `0.0.0.0`, which Railway's private network reaches over
   IPv4 (Settings → Networking shows "IPv4 & IPv6"). Only on an older project whose private network says
   IPv6 only, add `CHAIN_HOST` = `::`.
5. Do **not** generate a public domain for it.

## 3. Variables for `app`

Open **app → Variables → Raw Editor** and paste this, then replace the three `CHANGE_ME` values
(see "Making secrets" below):

```
MYSQL_HOST=${{MySQL.MYSQLHOST}}
MYSQL_PORT=${{MySQL.MYSQLPORT}}
MYSQL_ROOT_USER=root
MYSQL_ROOT_PASSWORD=${{MySQL.MYSQL_ROOT_PASSWORD}}
MYSQL_DB=meditrace
MYSQL_USER=meditrace_app
MYSQL_PASSWORD=CHANGE_ME_app_db_password
MONGO_URI=${{MongoDB.MONGO_URL}}
CHAIN_RPC_URL=http://${{chain.RAILWAY_PRIVATE_DOMAIN}}:8545
MEDITRACE_RESET_ON_START=1
MEDITRACE_DEV_CONSOLE=1
JWT_SECRET=CHANGE_ME_64_hex_characters
AES_KEY_HEX=CHANGE_ME_64_hex_characters
DEMO_PASSWORD=Meditrace@123
INSPECTOR_PASSWORD=CHANGE_ME_inspector_password
SHOW_DEMO_LOGINS=1
```

What they do:

- `${{...}}` are Railway references to the other services, so hosts and passwords are filled in for you.
  The service names must match exactly (`MySQL`, `MongoDB`, `chain`).
- `MYSQL_PASSWORD` becomes the password of the `meditrace_app` MySQL account the API uses
  (instead of the development password in `06_roles.sql`).
- `DEMO_PASSWORD` is the password of the demo organisation accounts shown on the login page.
- `INSPECTOR_PASSWORD` is **kept secret**: the inspector can open the DB terminal, which runs SQL on the
  database. Give it to your evaluator directly. While it differs from `DEMO_PASSWORD`, the login page
  does not list the inspector.
- To hide the demo buttons on the login page, set `SHOW_DEMO_LOGINS=0`. To switch the DB terminal off,
  set `MEDITRACE_DEV_CONSOLE=0`.

### Making secrets

Run this on your computer once for each value (Python is already installed for the project):

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Use one output for `JWT_SECRET`, another for `AES_KEY_HEX`, and any strong password for
`MYSQL_PASSWORD` and `INSPECTOR_PASSWORD`.

## 4. Public URL

**app → Settings → Networking → Generate Domain.** Railway sets `PORT` and the app listens on it.
You get a URL like `https://meditrace-production-xxxx.up.railway.app`.

## 5. Keep the databases private

The app reaches MySQL and MongoDB over the private network (`mysql.railway.internal`,
`mongodb.railway.internal`). Under **Settings → Networking** leave **Public access** off: if the page
shows an **Add Public Access** button, the database is already private and there is nothing to remove.
To look at the data from your computer, use `railway connect MySQL` (an encrypted tunnel) instead.

## 6. Deploy and check

1. Click **Deploy** (or redeploy `app` once the others are running).
2. **app → Deployments → View logs.** On the first start you should see, in order:
   `MySQL is up…`, `MongoDB is up…`, `Chain node is up`, `== init-db`, `== seed` …
   `Seed complete…`, then the Flask server starting. The seed takes about a minute.
3. Open `https://<your-domain>/api/health`: `mysql`, `mongodb` and `blockchain.contract_deployed`
   should all be `true`.
4. Open the site, sign in as `careplus` with the demo password, and as `inspector` with
   `INSPECTOR_PASSWORD`. Try `/verify/SP-PCM-2603` (TAMPERED).

## Resetting the demo

- **Clean data:** redeploy **chain**, then redeploy **app**. A fresh chain makes the app rebuild the
  database and demo data on its next start.
- If you redeploy only **chain**, also redeploy **app**: the app checks the chain when it starts.

## Troubleshooting

| Symptom in the app logs | Fix |
|---|---|
| `Chain node did not come up at http://chain.railway.internal:8545` | Check the service is named `chain` and is running. If its private network says IPv6 only, set its `CHAIN_HOST` to `::` and redeploy both. If its logs show `EAFNOSUPPORT`, remove `CHAIN_HOST`. |
| `MySQL did not come up` / `MongoDB did not come up` | The reference names must match the service names (`MySQL`, `MongoDB`). Check those services are running. |
| `MySQL refused the root login` | `MYSQL_ROOT_PASSWORD` must be `${{MySQL.MYSQL_ROOT_PASSWORD}}`. |
| Healthcheck failed | The first start seeds the data before the server listens; the healthcheck waits up to 10 minutes. Look at the log line where it stopped. |
| Map shows "servers are busy" | OpenStreetMap's public servers are rate-limited; the bundled Bengaluru places still show. |
| Prescription OCR fails | Tesseract is installed in the image; check the app logs for the error. |

## Running it locally is unchanged

`docker compose up --build` and `start.bat` still work as before; all new variables have the same
defaults as the earlier versions.
