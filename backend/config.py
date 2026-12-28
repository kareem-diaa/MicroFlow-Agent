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

# --- Secrets -----------------------------------------------------------------
# On Huawei Cloud the master key is unwrapped once at start-up by DEW (KMS), see backend/cloud/keys.py.
# For the local demo we generate a development key and warn loudly.
from .cloud.keys import cloud_master_key  # noqa: E402

_master = os.getenv("MICROFLOW_MASTER_KEY")
_cloud_key = cloud_master_key()
if _cloud_key:
    MASTER_KEY = _cloud_key
elif _master:
    MASTER_KEY = base64.b64decode(_master)
    if len(MASTER_KEY) != 32:
        raise RuntimeError("MICROFLOW_MASTER_KEY must be 32 bytes, base64-encoded")
else:
    _key_file = BASE_DIR / ".dev_master_key"
    if _key_file.exists():
        MASTER_KEY = base64.b64decode(_key_file.read_text().strip())
    else:
        MASTER_KEY = secrets.token_bytes(32)
        _key_file.write_text(base64.b64encode(MASTER_KEY).decode())
        try:
            _key_file.chmod(0o600)
        except OSError:
            pass
    warnings.warn(
        "MICROFLOW_MASTER_KEY not set: using a local development key file. "
        "Never use this mode in production.",
        stacklevel=1,
    )

JWT_SECRET = os.getenv("MICROFLOW_JWT_SECRET") or base64.b64encode(MASTER_KEY[::-1]).decode()
JWT_ALGORITHM = "HS256"
JWT_TTL_MINUTES = int(os.getenv("MICROFLOW_JWT_TTL_MINUTES", "60"))

# --- Input limits --------------------------------------------------------------
MAX_UPLOAD_BYTES = int(os.getenv("MICROFLOW_MAX_UPLOAD_BYTES", str(5 * 1024 * 1024)))
MAX_LOGIN_FAILURES = 5
LOCKOUT_MINUTES = 15

# --- Demo users (development seed only) ---------------------------------------
DEMO_PASSWORD = os.getenv("MICROFLOW_DEMO_PASSWORD", "Demo@2026!")
SEED_DEMO_USERS = os.getenv("MICROFLOW_SEED_DEMO", "1") == "1"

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
        "max_plans_stress_tested": 400,
    },
}
