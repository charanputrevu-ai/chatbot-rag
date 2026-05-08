"""Add hashed_password to users table

Revision ID: 001_add_hashed_password
Revises: 
Create Date: 2026-05-08 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_add_hashed_password'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Add hashed_password column to users table
    op.add_column('users', sa.Column('hashed_password', sa.String(255), nullable=True))


def downgrade() -> None:
    # Remove hashed_password column
    op.drop_column('users', 'hashed_password')
