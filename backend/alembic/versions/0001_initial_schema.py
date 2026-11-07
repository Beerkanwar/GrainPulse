"""Initial schema for GrainPulse v1.0

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-11-07 15:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from app.db.base import Base
import app.db.models # Ensure all models are imported

# revision identifiers, used by Alembic.
revision = '0001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind)

def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)

