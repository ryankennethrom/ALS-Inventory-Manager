import sqlite3

import DB

import secrets


BARCODE_PREFIX = "NOTYETSET"



def _connect():
    """
    Open a database connection using the existing DB helpers.
    """
    conn = DB.connect(DB.get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def get_product_item_description(product_name):
    """
    Return the item description for an existing product.

    Returns:
        str | None:
            The description, or None if no matching product exists.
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

def get_product_names():
    """
    Return every ProductName in the Products table.

    Returns:
        list[str]:
            Product names sorted case-insensitively.
    """

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT ProductName
            FROM Products
            WHERE ProductName IS NOT NULL
              AND TRIM(ProductName) <> ''
            ORDER BY ProductName COLLATE NOCASE ASC
            """
        ).fetchall()

    return [
        row["ProductName"]
        for row in rows
        ]

def get_product_name_by_item_description(
    item_description,
):
    """
    Return the product name whose ItemDescription matches the supplied
    description.

    Matching is case-insensitive and ignores surrounding whitespace.

    Returns:
        str | None:
            The matching product name, or None if no match exists.
    """
    if item_description is None:
        return None

    if not str(item_description).strip():
        return None

    with _connect() as conn:
        row = conn.execute(
            """
            SELECT ProductName
            FROM Products
            WHERE TRIM(ItemDescription) =
                  TRIM(?) COLLATE NOCASE
            LIMIT 1
            """,
            (str(item_description),),
        ).fetchone()

    return row["ProductName"] if row else None


def get_product_by_item_description(
    item_description,
):
    """
    Return the complete product row whose ItemDescription matches the
    supplied description.

    Matching is case-insensitive and ignores surrounding whitespace.

    Returns:
        dict | None:
            The product row, or None if no match exists.
    """
    if item_description is None:
        return None

    if not str(item_description).strip():
        return None

    with _connect() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM Products
            WHERE TRIM(ItemDescription) =
                  TRIM(?) COLLATE NOCASE
            LIMIT 1
            """,
            (str(item_description),),
        ).fetchone()

    return dict(row) if row else None


def get_all_products():
    """
    Return all products ordered by ProductName.

    Returns:
        list[dict]:
            Product rows.
    """
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM Products
            ORDER BY ProductName COLLATE NOCASE
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def _generate_barcode_contains(conn):
    """
    Generate a unique barcode placeholder.

    The database UNIQUE constraint remains the final protection
    against duplicate values.
    """
    while True:
        barcode_contains = (
            f"{BARCODE_PREFIX}{secrets.randbelow(1_000_000_000):09d}"
        )

        existing = conn.execute(
            """
            SELECT 1
            FROM Products
            WHERE BarcodeContains = ?
            LIMIT 1
            """,
            (barcode_contains,),
        ).fetchone()

        if existing is None:
            return barcode_contains

def create_product(
    product_name,
    unit_of_measure,
    item_description,
    station,
    is_consumable,
    low_supply_count,
    conn,
    emergency_count=0,
    is_discontinued="n",
):
    product_name = str(product_name).strip()
    unit_of_measure = str(unit_of_measure).strip()
    item_description = str(item_description).strip()
    station = str(station).strip()
    is_consumable = str(is_consumable).strip().lower()
    is_discontinued = str(is_discontinued).strip().lower()

    if not product_name:
        raise ValueError("Product name is required.")

    if not unit_of_measure:
        raise ValueError("Unit of measure is required.")

    if not item_description:
        raise ValueError("Item description is required.")

    if not station:
        raise ValueError("Station is required.")

    if is_consumable not in {"y", "n"}:
        raise ValueError("IsConsumable must be 'y' or 'n'.")

    if is_discontinued not in {"y", "n"}:
        raise ValueError("IsDiscontinued must be 'y' or 'n'.")

    try:
        low_supply_count = int(low_supply_count)
        emergency_count = int(emergency_count)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Supply counts must be whole numbers."
        ) from error

    try:
        emergency_count = int(emergency_count)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Emergency count must be a whole number."
        ) from error

    if low_supply_count < 0:
        raise ValueError("Low supply count cannot be negative.")

    if emergency_count < 0:
        raise ValueError("Emergency count cannot be negative.")

    if low_supply_count < emergency_count:
        raise ValueError(
            "Low supply count must be greater than or equal to "
            "emergency count."
        )

    owns_connection = conn is None

    if owns_connection:
        conn = _connect()

    try:
        barcode_contains = _generate_barcode_contains(conn)

        conn.execute(
            """
            INSERT INTO Products (
                ProductName,
                BarcodeContains,
                UnitOfMeasure,
                ItemDescription,
                Station,
                IsConsumable,
                LowSupplyCount,
                EmergencyCount,
                IsDiscontinued
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_name,
                barcode_contains,
                unit_of_measure,
                item_description,
                station,
                is_consumable,
                low_supply_count,
                emergency_count,
                is_discontinued,
            ),
        )

        if owns_connection:
            conn.commit()

        return {
            "ProductName": product_name,
            "BarcodeContains": barcode_contains,
            "UnitOfMeasure": unit_of_measure,
            "ItemDescription": item_description,
            "Station": station,
            "IsConsumable": is_consumable,
            "LowSupplyCount": low_supply_count,
            "EmergencyCount": emergency_count,
            "IsDiscontinued": is_discontinued,
        }

    except Exception:
        if owns_connection:
            conn.rollback()
        raise

    finally:
        if owns_connection:
            conn.close()
