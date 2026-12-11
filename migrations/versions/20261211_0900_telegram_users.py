"""telegram users"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b1f0c4d2a901"
down_revision: str | None = "a44ebfdb5de5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column("users", "email", existing_type=sa.String(320), nullable=True)
    op.add_column("users", sa.Column("telegram_id", sa.BigInteger(), nullable=True))
    op.add_column("users", sa.Column("username", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("language", sa.String(2), nullable=False, server_default="uz"))
    op.add_column(
        "users", sa.Column("theme", sa.String(10), nullable=False, server_default="system")
    )
    op.add_column("users", sa.Column("referral_code", sa.String(8), nullable=True))
    op.add_column("users", sa.Column("referred_by_id", sa.Integer(), nullable=True))
    # Existing users get a code too.
    op.execute("UPDATE users SET referral_code = substr(md5(random()::text || id::text), 1, 8)")
    op.alter_column("users", "referral_code", nullable=False)
    op.alter_column("users", "language", server_default=None)
    op.alter_column("users", "theme", server_default=None)
    op.create_unique_constraint(op.f("uq_users_telegram_id"), "users", ["telegram_id"])
    op.create_unique_constraint(op.f("uq_users_referral_code"), "users", ["referral_code"])
    op.create_index(op.f("ix_users_referred_by_id"), "users", ["referred_by_id"])
    op.create_foreign_key(
        op.f("fk_users_referred_by_id_users"),
        "users",
        "users",
        ["referred_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    # Telegram users have no email, so the older schema cannot hold them.
    op.execute("DELETE FROM users WHERE email IS NULL")
    for column in (
        "referred_by_id",
        "referral_code",
        "theme",
        "language",
        "username",
        "telegram_id",
    ):
        op.drop_column("users", column)
    op.alter_column("users", "email", existing_type=sa.String(320), nullable=False)
