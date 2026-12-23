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


def get_vendor_detail_id(
    supplier_name,
    product_name,
    conn=None,
):
    """
    Find ProductVendorDetails.id using:

        SupplierName -> VendorNumber
        ProductName  -> ProductName

    Returns:
        int | None:
            Matching ProductVendorDetails.id, or None if no match exists.
    """
    supplier_name = str(supplier_name or "").strip()
    product_name = str(product_name or "").strip()

    if not supplier_name or not product_name:
        return None

    owns_connection = conn is None

    if owns_connection:
        conn = _connect()

    try:
        row = conn.execute(
            """
            SELECT id
            FROM ProductVendorDetails
            WHERE TRIM(VendorNumber) COLLATE NOCASE = ?
              AND TRIM(ProductName) COLLATE NOCASE = ?
            LIMIT 1
            """,
            (
                supplier_name,
                product_name,
            ),
        ).fetchone()

        if row is None:
            return None

        try:
            return row["id"]
        except TypeError:
            return row[0]

    finally:
        if owns_connection:
            conn.close()

def create_vendor_detail(
    product_name,
    price,
    als_item_number,
    vendor_number,
    vendor_item_number,
    conn=None,
):
    """
    Create a ProductVendorDetails row and return its database ID.

    When conn is supplied, the caller owns the transaction. The
    function does not commit or close that connection.
    """
    product_name = str(product_name or "").strip()
    vendor_number = str(vendor_number or "").strip()
    als_item_number = str(als_item_number or "").strip()
    vendor_item_number = str(vendor_item_number or "").strip()

    if not product_name:
        raise ValueError(
            "ProductName is required to create a vendor record."
        )

    if not vendor_number:
        raise ValueError(
            "VendorNumber is required to create a vendor record."
        )

    owns_connection = conn is None

    if owns_connection:
        conn = _connect()

    try:
        cursor = conn.execute(
            """
            INSERT INTO ProductVendorDetails (
                ProductName,
                Price,
                AlsItemNumber,
                VendorNumber,
                VendorItemNumber
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                product_name,
                price,
                als_item_number,
                vendor_number,
                vendor_item_number,
            ),
        )

        vendor_id = cursor.lastrowid

        if owns_connection:
            conn.commit()

        return int(vendor_id)

    except Exception:
        if owns_connection:
            conn.rollback()

        raise

    finally:
        if owns_connection:
            conn.close()

def get_vendor_detail_by_id(
    vendor_id,
    conn=None,
):
    """
    Return one ProductVendorDetails row by ID.
    """
    if vendor_id is None:
        return None

    owns_connection = conn is None

    if owns_connection:
        conn = _connect()

    try:
        row = conn.execute(
            """
            SELECT
                id,
                ProductName,
                Price,
                AlsItemNumber,
                VendorNumber,
                VendorItemNumber
            FROM ProductVendorDetails
            WHERE id = ?
            LIMIT 1
            """,
            (vendor_id,),
        ).fetchone()

        return dict(row) if row is not None else None

    finally:
        if owns_connection:
            conn.close()


def update_vendor_detail(
    vendor_id,
    product_name,
    price,
    als_item_number,
    vendor_number,
    vendor_item_number,
    conn=None,
):
    """
    Update an existing ProductVendorDetails record.

    When conn is supplied, the caller owns the transaction.
    """
    if vendor_id is None:
        raise ValueError(
            "A vendor detail ID is required."
        )

    owns_connection = conn is None

    if owns_connection:
        conn = _connect()

    try:
        cursor = conn.execute(
            """
            UPDATE ProductVendorDetails
            SET ProductName = ?,
                Price = ?,
                AlsItemNumber = ?,
                VendorNumber = ?,
                VendorItemNumber = ?
            WHERE id = ?
            """,
            (
                product_name,
                price,
                als_item_number,
                vendor_number,
                vendor_item_number,
                vendor_id,
            ),
        )

        if cursor.rowcount == 0:
            raise ValueError(
                f"ProductVendorDetails row {vendor_id} "
                "was not found."
            )

        if owns_connection:
            conn.commit()

        return int(vendor_id)

    except Exception:
        if owns_connection:
            conn.rollback()

        raise

    finally:
        if owns_connection:
            conn.close()
