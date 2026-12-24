"""Creates notification_db when it is missing, then exits. Run before the migrations (see the Dockerfile).

infra/postgres/init creates every database, but only on the first start of an empty PostgreSQL volume. A volume made
before this service existed has no notification_db, so the service creates its own on start.
"""

import logging
import sys

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

from notification_service.config import get_settings


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    log = logging.getLogger("notification_service.ensure_db")
    url = make_url(get_settings().database_url)
    try:
        # The server's maintenance database "postgres" always exists
        with psycopg.connect(host=url.host, port=url.port or 5432, user=url.username, password=url.password,
                             dbname="postgres", autocommit=True, connect_timeout=10) as connection:
            if connection.execute("SELECT 1 FROM pg_database WHERE datname = %s", (url.database,)).fetchone():
                return
            connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(url.database)))
            log.info("Created database %s", url.database)
    except psycopg.Error as exc:
        sys.exit(f"Cannot prepare database {url.database}: {exc}")


if __name__ == "__main__":
    main()
