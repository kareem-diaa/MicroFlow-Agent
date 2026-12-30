"""Central configuration. Every value can be overridden with an environment variable."""
from __future__ import annotations

import base64
import os
import secrets
import warnings
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader. Real environment variables always win."""
    if os.getenv("MICROFLOW_SKIP_DOTENV") == "1" or not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and key and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_dotenv(BASE_DIR / ".env")
MODEL_DIR = BASE_DIR / "models"
MODEL_DIR.mkdir(exist_ok=True)

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'microflow.db'}")
REDIS_URL = os.getenv("REDIS_URL", "")  # optional; in-memory cache is used when empty

# "local" is for a laptop and the public demo with synthetic data. Anything else is treated as a real deployment:
# every secret must be given, and there are no demo users unless they are asked for.
ENVIRONMENT = os.getenv("MICROFLOW_ENV", "local").strip().lower() or "local"
IS_LOCAL = ENVIRONMENT == "local"

# --- Secrets -----------------------------------------------------------------
# On Huawei Cloud the master key is unwrapped once at start-up by DEW (KMS), see backend/cloud/keys.py.
# For the local demo we generate a development key and warn loudly.
from .cloud.keys import cloud_master_key  # noqa: E402


def _dev_secret(name: str) -> bytes:
    """32 random bytes, created once per machine and kept in a file that git ignores. Local mode only."""
    path = BASE_DIR / name
    if path.exists():
        return base64.b64decode(path.read_text().strip())
    value = secrets.token_bytes(32)
    path.write_text(base64.b64encode(value).decode())
    try:
        path.chmod(0o600)
    except OSError:
        pass
    return value


_master = os.getenv("MICROFLOW_MASTER_KEY")
_cloud_key = cloud_master_key()
if _cloud_key:
    MASTER_KEY = _cloud_key
elif _master:
    MASTER_KEY = base64.b64decode(_master)
    if len(MASTER_KEY) != 32:
        raise RuntimeError("MICROFLOW_MASTER_KEY must be 32 bytes, base64-encoded")
elif not IS_LOCAL:
    raise RuntimeError("Set MICROFLOW_MASTER_KEY or MICROFLOW_MASTER_KEY_CIPHERTEXT: a deployment cannot use a development key")
else:
    MASTER_KEY = _dev_secret(".dev_master_key")
    warnings.warn(
        "MICROFLOW_MASTER_KEY not set: using a local development key file. "
        "Never use this mode in production.",
        stacklevel=1,
    )

# Signs the login tokens. It must be independent of the master key, so that one leaked secret does not open the other door.
JWT_SECRET = os.getenv("MICROFLOW_JWT_SECRET", "")
if not JWT_SECRET and IS_LOCAL:
    JWT_SECRET = base64.b64encode(_dev_secret(".dev_jwt_secret")).decode()
if len(JWT_SECRET) < 32:
    raise RuntimeError("MICROFLOW_JWT_SECRET must be a random value of at least 32 characters")
if JWT_SECRET in (base64.b64encode(MASTER_KEY).decode(), base64.b64encode(MASTER_KEY[::-1]).decode()):
    raise RuntimeError("MICROFLOW_JWT_SECRET must be different from the master key")
JWT_ALGORITHM = "HS256"
JWT_TTL_MINUTES = int(os.getenv("MICROFLOW_JWT_TTL_MINUTES", "60"))

# --- Input limits --------------------------------------------------------------
MAX_UPLOAD_BYTES = int(os.getenv("MICROFLOW_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
MAX_LOGIN_FAILURES = 5
LOCKOUT_MINUTES = 15

# --- Demo users ------------------------------------------------------------------
# On by default in local mode only. The default password is public, so a deployment that wants demo users must set its own.
_PUBLIC_DEMO_PASSWORD = "Demo@2026!"
DEMO_PASSWORD = os.getenv("MICROFLOW_DEMO_PASSWORD") or _PUBLIC_DEMO_PASSWORD
SEED_DEMO_USERS = (os.getenv("MICROFLOW_SEED_DEMO") or ("1" if IS_LOCAL else "0")) == "1"
if SEED_DEMO_USERS and not IS_LOCAL and DEMO_PASSWORD == _PUBLIC_DEMO_PASSWORD:
    raise RuntimeError("Set MICROFLOW_DEMO_PASSWORD: the default demo password is public")

# --- Business policy (illustrative parameters, editable, not legal advice) ----
POLICY = {
    "min_history_months": 3,
    "max_repayment_to_inflow_ratio": 0.35,
    "min_score_for_auto_draft": 45,
    "human_review_required_below_score": 60,
    "simplified_tax_turnover_threshold_egp": 20_000_000,
    "low_cash_buffer_days": 7,
    "forecast_weeks": 13,
    # Cash Rescue Planner. The behaviour rates are assumptions until they are measured with real businesses.
    "rescue": {
        "max_shortfall_risk": 0.10,        # recommend only plans with <= 10% chance of running out of cash
        "min_cushion_days": 1,             # keep at least one day of spending in the bank every week
        "simulations": 2000,
        "reminder_delay_reduction": 0.20,
        "remind_if_delay_over": 10,        # days
        "supplier_extension_weeks": 2,
        "supplier_max_share": 0.20,
        "discount_rate": 0.02,
        "discount_days": 10,
        "discount_take_up": 0.40,
        "max_factored_invoices": 4,
        "max_factoring_candidates": 10,
        "max_plans_stress_tested": 400,    # cheapest first; if none is safe, all the others are screened too
        "loan_step": 5_000,                # loans are cut to the smallest safe amount in these steps
        "loan_lead_weeks": 2,              # from deciding to take a loan until the money arrives
        # How people may respond. "expected" uses the rates above. We do not know how likely each case is.
        "cases": {
            "optimistic": {"reminder_delay_reduction": 0.30, "discount_take_up": 0.60, "suppliers_accept": True},
            "expected": {"suppliers_accept": True},
            "pessimistic": {"reminder_delay_reduction": 0.0, "discount_take_up": 0.0, "suppliers_accept": False},
        },
    },
}
