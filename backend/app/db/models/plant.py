from sqlalchemy import Column, String, Boolean
from app.db.base import Base, TimestampMixin

class Plant(Base, TimestampMixin):
    __tablename__ = "plants"

    code = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    timezone = Column(String(50), default="Asia/Kolkata", nullable=False)
    currency = Column(String(10), default="INR", nullable=False)
    active = Column(Boolean, default=True, nullable=False)

