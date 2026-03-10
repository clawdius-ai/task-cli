"""Database connection and session management."""

from contextlib import contextmanager
from typing import Generator, Optional

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from models import Base
from config import get_config, Config


# Enable foreign key support for SQLite
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    """Enable foreign keys for SQLite connections."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


class DatabaseManager:
    """Manages database connections and sessions."""
    
    def __init__(self, config: Optional[Config] = None):
        """
        Initialize database manager.
        
        Args:
            config: Configuration instance. Uses global config if not provided.
        """
        self.config = config or get_config()
        self._engine: Optional[Engine] = None
        self._session_factory: Optional[sessionmaker] = None
    
    @property
    def engine(self) -> Engine:
        """Get or create the database engine."""
        if self._engine is None:
            self._engine = create_engine(
                self.config.database_url,
                echo=self.config.db_echo,
                pool_pre_ping=True,
            )
        return self._engine
    
    @property
    def session_factory(self) -> sessionmaker:
        """Get or create the session factory."""
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False,
            )
        return self._session_factory
    
    def create_tables(self) -> None:
        """Create all database tables."""
        Base.metadata.create_all(self.engine)
    
    def drop_tables(self) -> None:
        """Drop all database tables (use with caution!)."""
        Base.metadata.drop_all(self.engine)
    
    def get_session(self) -> Session:
        """
        Create a new database session.
        
        Returns:
            A new SQLAlchemy session.
        
        Note:
            Caller is responsible for closing the session.
        """
        return self.session_factory()
    
    @contextmanager
    def session_scope(self) -> Generator[Session, None, None]:
        """
        Provide a transactional scope around a series of operations.
        
        Yields:
            A database session that will be automatically committed
            on success or rolled back on error.
        
        Example:
            with db.session_scope() as session:
                task = Task(title="New task", owner_id=1)
                session.add(task)
        """
        session = self.get_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
    
    def close(self) -> None:
        """Close the database engine and clean up resources."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None


# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_db() -> DatabaseManager:
    """Get or create the global database manager."""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager


def set_db(db: DatabaseManager) -> None:
    """Set the global database manager (useful for testing)."""
    global _db_manager
    _db_manager = db


def reset_db() -> None:
    """Reset the global database manager."""
    global _db_manager
    if _db_manager is not None:
        _db_manager.close()
    _db_manager = None


def init_db() -> None:
    """Initialize the database (create tables if they don't exist)."""
    db = get_db()
    db.create_tables()


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """
    Convenience function to get a session scope.
    
    Yields:
        A database session with automatic commit/rollback.
    """
    with get_db().session_scope() as session:
        yield session
