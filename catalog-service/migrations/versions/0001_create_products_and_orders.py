"""create products and orders

Revision ID: 0001
Revises:
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    products = op.create_table(
        "products",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("price", sa.Numeric(10, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.CheckConstraint("price >= 0", name="ck_products_price"),
    )
    op.create_table(
        "orders",
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column(
            "product_id", sa.String(64), sa.ForeignKey("products.id"), nullable=False
        ),
        sa.Column("user_id", sa.String(64), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("metadata", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("quantity > 0", name="ck_orders_quantity"),
    )
    op.create_index("ix_orders_product_id", "orders", ["product_id"])
    op.create_index("ix_orders_user_id", "orders", ["user_id"])

    # The products that used to be in data.json.
    op.bulk_insert(
        products,
        [
            {"id": "1", "name": "Image Generation", "price": 8, "currency": "AED"},
            {"id": "2", "name": "Video Generation", "price": 8, "currency": "AED"},
            {"id": "3", "name": "Text Summarizer", "price": 10, "currency": "AED"},
            {"id": "4", "name": "Audio Generation", "price": 20, "currency": "AED"},
        ],
    )


def downgrade() -> None:
    op.drop_table("orders")
    op.drop_table("products")
