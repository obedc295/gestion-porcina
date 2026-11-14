from sqlalchemy import create_engine, text

from app.core.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)


def check_database() -> bool:
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
    return True
