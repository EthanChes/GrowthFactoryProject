"""SQLAlchemy models.

Importing this package registers every model on the shared ``db`` metadata, so
``db.create_all()`` (see the ``db-init`` CLI command) sees all tables.
"""
from app.models.criterion import Criterion
from app.models.saved import SavedStartup
from app.models.score import Score
from app.models.startup import Startup, StartupStatus
from app.models.user import User
from app.models.visit import Visit

__all__ = [
    "Criterion",
    "SavedStartup",
    "Score",
    "Startup",
    "StartupStatus",
    "User",
    "Visit",
]
