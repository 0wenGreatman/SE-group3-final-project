"""Connect test fixtures to the runner's disposable loopback database."""

from contextlib import contextmanager
import os

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url


@contextmanager
def fixture_database(case):
    url = make_url(os.environ["DATABASE_URL"])
    if (
        os.environ.get("APP_ENV") != "development"
        or os.environ.get("JOINPAL_ACCEPTANCE_CASE") != case
        or (url.drivername, url.host, url.port, url.database, url.username)
        != ("mysql+pymysql", "127.0.0.1", 13307, "joinpal", "root")
        or url.query
        or not url.password
        or url.password != os.environ.get("MYSQL_ROOT_PASSWORD")
    ):
        raise RuntimeError(f"{case} fixtures require the isolated acceptance database")

    engine = create_engine(url)
    try:
        with engine.begin() as conn:
            yield conn
    finally:
        engine.dispose()
