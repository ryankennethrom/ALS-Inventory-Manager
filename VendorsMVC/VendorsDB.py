import sqlite3

import DB


TABLE_NAME = "ProductVendorDetails"


def _connect():
    """
    Open a connection to the existing application database.
    """
    conn = DB.connect(DB.get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def get_matching_vendor(product_name, vendor_number):
    """
    Return the first exact product/vendor match.

    A match requires both ProductName and VendorNumber to match.

    Returns:
        dict:
            The matching database row.

        None:
            When no matching row exists.
    """
    if not product_name or not vendor_number:
        return None

    with _connect() as conn:
        row = conn.execute(
            f"""
            SELECT
                id,
                ProductName,
                AlsItemNumber,
                VendorNumber,
                VendorItemNumber
            FROM "{TABLE_NAME}"
            WHERE ProductName = ?
              AND VendorNumber = ?
            ORDER BY id
            LIMIT 1
            """,
            (
                product_name,
                vendor_number,
            ),
        ).fetchone()

    return dict(row) if row is not None else None


def get_vendors_for_product(product_name):
    """
    Return all vendor records associated with a product.

    Returns:
        list[dict]: Matching vendor rows, ordered by VendorNumber and id.
    """
    if not product_name:
        return []

    with _connect() as conn:
        rows = conn.execute(
            f"""
            SELECT
                id,
                ProductName,
                AlsItemNumber,
                VendorNumber,
                VendorItemNumber
            FROM "{TABLE_NAME}"
            WHERE ProductName = ?
            ORDER BY VendorNumber, id
            """,
            (product_name,),
        ).fetchall()

    return [dict(row) for row in rows]