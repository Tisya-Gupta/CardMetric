"""Create the configured database if needed and empty it. Only for test databases on this computer."""

import argparse

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app.core.config import get_settings

ALLOWED = ("_e2e", "_test")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--yes", action="store_true", required=True)
    parser.parse_args()
    url = make_url(get_settings().database_url)
    name = url.database or ""
    if not name.endswith(ALLOWED) or url.host not in ("localhost", "127.0.0.1"):
        raise SystemExit(f"Refusing to empty '{name}': only local databases ending in _e2e or _test")
    server = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        quoted = server.dialect.identifier_preparer.quote(name)
        connection.execute(text(f"DROP DATABASE IF EXISTS {quoted} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {quoted}"))
    print(f"{name} is empty")


if __name__ == "__main__":
    main()
