"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-08-27

"""
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_statuses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("parent_id", sa.Integer(), sa.ForeignKey("account_statuses.id"), nullable=True),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_account_statuses_code", "account_statuses", ["code"], unique=True)

    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("email_password_encrypted", sa.Text(), nullable=False),
        sa.Column("username", sa.String(length=255), nullable=False),
        sa.Column("account_password_encrypted", sa.Text(), nullable=False),
        sa.Column("status_id", sa.Integer(), sa.ForeignKey("account_statuses.id"), nullable=False),
        sa.Column("reserved_token", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("reserved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_accounts_email", "accounts", ["email"], unique=True)
    op.create_index("ix_accounts_status_id", "accounts", ["status_id"])
    op.create_index("ix_accounts_reserved_token", "accounts", ["reserved_token"])

    # Дефолтный корневой статус (id=1, code="1") — та же логика, что и в crud.ensure_default_status,
    # просто создаём его сразу при миграции, чтобы он гарантированно был доступен с самого начала.
    op.execute("INSERT INTO account_statuses (id, code, name) VALUES (1, '1', 'default')")
    op.execute("SELECT setval(pg_get_serial_sequence('account_statuses', 'id'), 1)")


def downgrade() -> None:
    op.drop_table("accounts")
    op.drop_table("account_statuses")
