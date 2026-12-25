"""
Database model base classes
============================
Shared declarative base and mixins for all ORM models.

1. Base: SQLAlchemy declarative base for every model class
2. TimestampMixin: adds created_at and updated_at automatically

Mixin pattern:
- Reuse via multiple inheritance
- Not used standalone; mixed into model classes
- TimestampMixin gives created_at and updated_at on each model
"""

from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, Integer, DateTime
from datetime import datetime, timezone, timedelta

# Declarative base — SQLAlchemy tracks all models through Base
Base = declarative_base()

# UTC+8 timezone for timestamps
BEIJING_TZ = timezone(timedelta(hours=8))


class TimestampMixin:
    """
    Timestamp mixin.

    Adds:
    - created_at: set on insert
    - updated_at: set on insert and every update
    """

    created_at = Column(DateTime, default=lambda: datetime.now(BEIJING_TZ))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(BEIJING_TZ),
        onupdate=lambda: datetime.now(BEIJING_TZ),
    )