"""
Startup database migrations
===========================
On app start, check DB revision and run Alembic upgrade when needed.
Migration scripts live under backend/alembic/versions/
"""
import logging
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Tuple

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import create_engine
from sqlalchemy.engine import Connection

logger = logging.getLogger(__name__)


class DatabaseMigrator:
    """Check revision and run Alembic upgrade head."""

    def __init__(self, db_url: str):
        self.db_url = db_url
        self.alembic_cfg = self._get_alembic_config()

    @contextmanager
    def database_connection(self) -> Generator[Connection, None, None]:
        """
        DB connection context for migration checks.

        3s connect timeout. Connection is released when the context exits.
        """
        engine = create_engine(
            self.db_url, connect_args={"connect_timeout": 3}
        )
        try:
            with engine.connect() as connection:
                yield connection
        except Exception as e:
            logger.error(f"Database connection error: {e}")
            raise

    def check_migration_needed(self) -> Tuple[bool, str, str]:
        """
        Whether a migration is required.

        Returns:
            Tuple[bool, str, str]: (needs migration, current revision, target revision)
        """
        with self.database_connection() as connection:
            context = MigrationContext.configure(connection)
            current_rev = context.get_current_revision()
            heads = context.get_current_heads()

        if not heads:
            logger.warning("No migration heads found. Database might not be initialized.")
            return True, current_rev or "None", "head"

        head_rev = heads[0]
        return current_rev != head_rev, current_rev or "None", head_rev

    def _get_alembic_config(self) -> Config:
        """
        Load Alembic config from backend/alembic.ini and inject the database URL.
        """
        project_root = Path(__file__).resolve().parents[2]
        alembic_cfg = Config(str(project_root / "alembic.ini"))
        alembic_cfg.set_main_option("sqlalchemy.url", self.db_url)
        return alembic_cfg

    def run_migrations(self) -> None:
        """
        Run migrations when current revision != head.

        Raises on failure.
        """
        try:
            needs_migration, current_rev, head_rev = self.check_migration_needed()

            if needs_migration:
                logger.info(f"Current revision: {current_rev}, upgrading to: {head_rev}")
                self.alembic_cfg.set_main_option("sqlalchemy.url", self.db_url)
                # Use command.upgrade; alembic.config.main ignores config= if passed incorrectly
                command.upgrade(self.alembic_cfg, "head")
                logger.info("Database migrations completed successfully")
            else:
                logger.info(f"Database is already at the latest version: {current_rev}")

        except Exception as e:
            logger.error(f"Error during database migration: {e}")
            raise