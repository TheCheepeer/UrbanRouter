"""Alembic environment configuration for Topology Service."""

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Ensure the app package is importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.models.base import Base  # noqa: E402

# Import all models so Base.metadata is fully populated
import app.models  # noqa: E402, F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Use Base.metadata as the target for autogenerate support
target_metadata = Base.metadata

# Override sqlalchemy.url from settings (DATABASE_URL) if available.
# Convert asyncpg URI to psycopg2 for Alembic (sync driver).
try:
    from app.config.settings import settings

    sync_url = settings.sqlalchemy_database_uri.replace(
        "postgresql+asyncpg://", "postgresql+psycopg://"
    )
    config.set_main_option("sqlalchemy.url", sync_url)
except Exception:
    # Fall back to alembic.ini value if settings cannot be loaded
    pass


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
