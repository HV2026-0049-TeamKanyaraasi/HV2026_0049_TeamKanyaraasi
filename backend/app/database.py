import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from typing import Any
import os

# Ensure upload directory exists when backend starts
UPLOAD_DIR = os.environ.get('UPLOAD_DIR', '/tmp/swg_uploads')
try:
    os.makedirs(UPLOAD_DIR, exist_ok=True)
except Exception:
    pass

# Lazy engine/provider that respects DATABASE_URL changes at runtime (useful for tests)
_engine_cache = None
_engine_url = None


def _get_engine():
    global _engine_cache, _engine_url
    db_url = os.environ.get('DATABASE_URL', 'sqlite:///./dev.db')
    if _engine_cache is None or db_url != _engine_url:
        # create a new engine for this DATABASE_URL
        connect_args = {"check_same_thread": False} if db_url.startswith('sqlite') else {}
        _engine_cache = create_engine(db_url, connect_args=connect_args)
        _engine_url = db_url
    return _engine_cache


class _EngineProxy:
    def __getattr__(self, item: str) -> Any:
        engine = _get_engine()
        return getattr(engine, item)


# Expose engine proxy and a SessionLocal callable
engine = _EngineProxy()


def SessionLocal():
    """Return a new SQLAlchemy Session bound to the current engine."""
    eng = _get_engine()
    return sessionmaker(autocommit=False, autoflush=False, bind=eng)()

Base = declarative_base()
