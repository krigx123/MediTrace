"""Runtime configuration (override any value with an environment variable or .env)."""
import os
from dotenv import load_dotenv

load_dotenv()


def _env(name, default=None):
    return os.environ.get(name, default)


MYSQL = dict(
    host=_env("MYSQL_HOST", "127.0.0.1"),
    port=int(_env("MYSQL_PORT", "3306")),
    user=_env("MYSQL_USER", "meditrace_app"),
    password=_env("MYSQL_PASSWORD", "meditrace_app_pw"),
    database=_env("MYSQL_DB", "meditrace"),
)
# Admin connection used only by `manage.py init-db` (creates schema, roles, users)
MYSQL_ROOT_USER = _env("MYSQL_ROOT_USER", "root")
MYSQL_ROOT_PASSWORD = _env("MYSQL_ROOT_PASSWORD", "root")

MONGO_URI = _env("MONGO_URI", "mongodb://127.0.0.1:27017")
MONGO_DB = _env("MONGO_DB", "meditrace")

CHAIN_RPC_URL = _env("CHAIN_RPC_URL", "http://127.0.0.1:8545")
# Standard Hardhat/Ganache development mnemonic. Development only: in production every
# organisation signs with its own wallet (MetaMask) and no key is held by the server.
CHAIN_MNEMONIC = _env("CHAIN_MNEMONIC", "test test test test test test test test test test test junk")
CHAIN_ACCOUNTS = int(_env("CHAIN_ACCOUNTS", "40"))

JWT_SECRET = _env("JWT_SECRET", "change-me-in-production-meditrace-dev-secret")
JWT_TTL_HOURS = int(_env("JWT_TTL_HOURS", "8"))
# 32-byte AES-256 key (hex) used to encrypt prescription images and OCR text at rest
AES_KEY_HEX = _env("AES_KEY_HEX", "6d656469747261636564657661657332353663686f6f73652d796f75722d6b65")

CORS_ORIGINS = _env("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
MAX_UPLOAD_MB = int(_env("MAX_UPLOAD_MB", "5"))
STATE_FILE = _env("STATE_FILE", os.path.join(os.path.dirname(__file__), "chain_state.json"))

# Demo accounts created by `manage.py seed`. For a public deployment set INSPECTOR_PASSWORD to a secret:
# the inspector can open the DB terminal. SHOW_DEMO_LOGINS=0 hides the demo buttons on the login page.
DEMO_PASSWORD = _env("DEMO_PASSWORD", "Meditrace@123")
INSPECTOR_PASSWORD = _env("INSPECTOR_PASSWORD", DEMO_PASSWORD)
SHOW_DEMO_LOGINS = _env("SHOW_DEMO_LOGINS", "1").lower() not in ("0", "false", "no", "off")
# Passwords of the two read-only demo MySQL accounts created by 06_roles.sql
MYSQL_RO_PASSWORD = _env("MYSQL_RO_PASSWORD")
