"""Creates a business and its first user in a deployment without demo users. The password is asked for, never passed on the command line.

    python scripts/create_user.py --email mona@example.com --name "Mona Hassan" --business "Al-Nour Bakery Supplies" --tax-id 512-884-301
    python scripts/create_user.py --email adviser@example.com --name "An Adviser" --role advisor --business-id 1
"""
from __future__ import annotations

import argparse
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from backend.database import Business, SessionLocal, User, init_db  # noqa: E402
from backend.security import audit, encrypt_field, hash_password  # noqa: E402

MIN_PASSWORD = 12


def create_user(email: str, name: str, role: str, password: str, business: str | None = None, tax_id: str = "", sector: str = "general",
                city: str = "", business_id: int | None = None) -> int:
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"The password needs at least {MIN_PASSWORD} characters")
    with SessionLocal() as db:
        if db.execute(select(User).where(User.email == email.lower())).scalar_one_or_none():
            raise ValueError("This e-mail already has an account")
        if business_id is None:
            if not business:
                raise ValueError("Give --business for a new business or --business-id for an existing one")
            row = Business(name=business, sector=sector, city=city, commercial_register_enc=encrypt_field("", "business.commercial_register"),
                           tax_id_enc=encrypt_field(tax_id, "business.tax_id"))
            db.add(row)
            db.flush()
            business_id = row.id
        elif db.get(Business, business_id) is None:
            raise ValueError("There is no business with this id")
        owner = role == "sme_owner"
        db.add(User(email=email.lower(), full_name=name, role=role, password_hash=hash_password(password),
                    business_id=business_id if owner else None, assigned_business_ids=[] if owner else [business_id]))
        db.commit()
        audit(db, "system.user_created", "system", "system", business_id, {"role": role})
        return business_id


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--email", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--role", choices=["sme_owner", "advisor", "auditor"], default="sme_owner")
    p.add_argument("--business")
    p.add_argument("--business-id", type=int)
    p.add_argument("--tax-id", default="")
    p.add_argument("--sector", default="general")
    p.add_argument("--city", default="")
    a = p.parse_args()
    first = getpass.getpass("Password: ")
    if first != getpass.getpass("Again: "):
        sys.exit("The passwords are different")
    init_db()
    try:
        bid = create_user(a.email, a.name, a.role, first, a.business, a.tax_id, a.sector, a.city, a.business_id)
    except ValueError as exc:
        sys.exit(str(exc))
    print(f"Created {a.role} for business {bid}")
