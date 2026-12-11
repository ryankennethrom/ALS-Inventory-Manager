import sqlite3

import DB


def _connect():
    conn = DB.connect(DB.get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def get_product_item_description(product_name):
    """
    Return the item description for an existing product.

    Returns:
        str | None: The description, or None if no matching product exists.
    """
    if not product_name:
        return None

    with _connect() as conn:
        row = conn.execute(
            """
            SELECT ItemDescription
            FROM Products
            WHERE ProductName = ?
            LIMIT 1
            """,
            (product_name,),
        ).fetchone()

    return row["ItemDescription"] if row else None