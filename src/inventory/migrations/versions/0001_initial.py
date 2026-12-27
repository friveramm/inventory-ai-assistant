"""Esquema inicial.

Usa IF NOT EXISTS para adoptar, sin perder datos, las bases creadas antes
de incorporar Alembic.
"""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id   integer PRIMARY KEY,
    name text NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS suppliers (
    id             integer PRIMARY KEY,
    name           text NOT NULL UNIQUE,
    lead_time_days integer NOT NULL CHECK (lead_time_days > 0)
);

CREATE TABLE IF NOT EXISTS products (
    id          integer PRIMARY KEY,
    sku         text NOT NULL UNIQUE,
    name        text NOT NULL,
    category_id integer NOT NULL REFERENCES categories (id),
    supplier_id integer NOT NULL REFERENCES suppliers (id),
    unit_cost   numeric(12, 0) NOT NULL CHECK (unit_cost > 0),
    min_stock   integer NOT NULL CHECK (min_stock >= 0),
    is_critical boolean NOT NULL
);

CREATE TABLE IF NOT EXISTS movements (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id integer NOT NULL REFERENCES products (id),
    kind       text NOT NULL CHECK (kind IN ('in', 'out', 'adjustment')),
    quantity   integer NOT NULL,
    moved_at   timestamp NOT NULL,
    CHECK (quantity <> 0 AND (kind = 'adjustment' OR quantity > 0))
);

CREATE INDEX IF NOT EXISTS movements_product_date
    ON movements (product_id, moved_at);

CREATE OR REPLACE VIEW product_stock AS
SELECT p.id AS product_id,
       p.sku,
       COALESCE(SUM(CASE WHEN m.kind = 'out' THEN -m.quantity
                         ELSE m.quantity END), 0)::integer AS stock
FROM products p
LEFT JOIN movements m ON m.product_id = p.id
GROUP BY p.id, p.sku;
"""


def upgrade() -> None:
    for statement in SCHEMA.split(";"):
        if statement.strip():
            op.execute(statement)


def downgrade() -> None:
    op.execute("DROP VIEW product_stock")
    op.execute("DROP TABLE movements, products, suppliers, categories")
