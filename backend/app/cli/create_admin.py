"""Create an administrator: `python -m app.cli.create_admin EMAIL NAME EDITOR` (asks for the password)."""

import argparse
import getpass

from sqlalchemy import select

from app.core.db import get_session_factory
from app.models import AdminUser
from app.security.passwords import hash_password, is_common
from app.services import audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email")
    parser.add_argument("name")
    parser.add_argument("role", choices=["EDITOR", "REVIEWER", "SUPERADMIN"])
    arguments = parser.parse_args()
    password = getpass.getpass("Password (at least 12 characters): ")
    if len(password) < 12 or is_common(password):
        raise SystemExit("Choose a longer, less common password")
    with get_session_factory()() as db:
        if db.scalar(select(AdminUser.id).where(AdminUser.email == arguments.email)):
            raise SystemExit("This administrator already exists")
        admin = AdminUser(
            email=arguments.email, display_name=arguments.name, roles=[arguments.role],
            password_hash=hash_password(password),
        )  # fmt: skip
        db.add(admin)
        db.flush()
        audit.record(
            db, action="ADMIN.CREATE", entity_type="admin_user", entity_id=admin.id,
            details={"role": arguments.role},
        )  # fmt: skip
        db.commit()
    print(f"Created {arguments.role.lower()} {arguments.email}")


if __name__ == "__main__":
    main()
