"""
Database stub — Clarity uses Firebase/Firestore, not SQLAlchemy.

This file exists only so old imports (`from database import init_db, get_db, Base`)
don't crash the app.  Everything real lives in services/firestore_service.py.
"""

import logging

logger = logging.getLogger(__name__)


class _FakeBase:
    """Stub so `from database import Base` doesn't blow up."""
    metadata = type("meta", (), {"create_all": lambda self, **kw: None})()


Base = _FakeBase()


def init_db():
    """No-op — we use Firestore, not SQLAlchemy."""
    logger.info("Database: using Firebase/Firestore (SQLAlchemy skipped)")


def get_db():
    """No-op generator — kept for import compatibility."""
    yield None
