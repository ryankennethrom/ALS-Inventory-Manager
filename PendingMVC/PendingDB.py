import csv
import hashlib
import json
import sqlite3

from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

import DB


SOURCE_COLUMNS = (
    "PONum",
    "Line",
    "PODate",
    "SupplierName",
    "ALSItem#",
    "SupplItem#",
    "ItemDescrip",
    "OrdQty",
    "UnitPrice",
    "Curr",
    "UOM",
    "OrdAmt",
    "RcvQty",
    "RcvAmt",
    "InvQty",
    "InvAmt",
    "DelivDate",
    "Requestor",
    "ReqNum",
    "Buyer",
    "HdrStat",
    "LineStat",
    "Location",
    "Dept",
    "NtrlAcct",
    "ShipToLocation",
    "CEPNum",
    "DocStyle",
    "PayGroup",
    "SupplSite",
    "RcvAmtLessInvAmt",
    "RcvQtyLessInvQty",
    "addl_info_key",
)

SKIP_ORDER = "__skip_order__"

ALLOWED_SHIP_TO_LOCATION = (
    "CA AB Edmonton 9450 17th Ave NW EMAM"
)

CREATE_PENDING_SQL = """
CREATE TABLE IF NOT EXISTS Pending (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,

    ImportId INTEGER NOT NULL,

    "ProductName" TEXT NOT NULL
        REFERENCES Products (ProductName),

    "PONum" TEXT,
    "OrdQty" TEXT,

    "VendorID" INTEGER NOT NULL
        REFERENCES ProductVendorDetails (id),

    "Line" TEXT,
    "PODate" TEXT,
    "SupplierName" TEXT,
    "ALSItem#" TEXT,
    "SupplItem#" TEXT,
    "ItemDescrip" TEXT,
    "UnitPrice" REAL,
    "Curr" TEXT,
    "UOM" TEXT,
    "OrdAmt" TEXT,
    "RcvQty" TEXT,
    "RcvAmt" TEXT,
    "InvQty" TEXT,
    "InvAmt" TEXT,
    "DelivDate" TEXT,
    "Requestor" TEXT,
    "ReqNum" TEXT,
    "Buyer" TEXT,
    "HdrStat" TEXT,
    "LineStat" TEXT,
    "Location" TEXT,
    "Dept" TEXT,
    "NtrlAcct" TEXT,
    "ShipToLocation" TEXT,
    "CEPNum" TEXT,
    "DocStyle" TEXT,
    "PayGroup" TEXT,
    "SupplSite" TEXT,
    "RcvAmtLessInvAmt" TEXT,
    "RcvQtyLessInvQty" TEXT,
    "addl_info_key" TEXT
)
"""

CREATE_IMPORTS_SQL = """
CREATE TABLE IF NOT EXISTS PendingImports (
    ImportId INTEGER PRIMARY KEY AUTOINCREMENT,
    SourceFile TEXT NOT NULL,
    ImportedAt TEXT NOT NULL,
    DataHash TEXT NOT NULL
)
"""

CREATE_PENDING_RECEIPTS_VIEW_SQL = """
CREATE VIEW PendingReceipts AS
WITH all_received_logs AS (
    SELECT
        "ProductName",
        "PONumber",
        "Quantity"
    FROM ConsumableLogs

    UNION ALL

    SELECT
        "ProductName",
        "PONumber",
        "Quantity"
    FROM NonConsumableLogs
    WHERE "ActionType" = 'Received'
),

received_totals AS (
    SELECT
        "ProductName",
        "PONumber",
        SUM(
            COALESCE(
                CAST("Quantity" AS REAL),
                0
            )
        ) AS "QuantityReceived"
    FROM all_received_logs
    GROUP BY
        "ProductName",
        "PONumber"
)

SELECT
    p."ProductName",
    p."PONum",
    p."OrdQty",
    COALESCE(
        r."QuantityReceived",
        0
    ) AS "QuantityReceived",
    (
        COALESCE(
            CAST(p."OrdQty" AS REAL),
            0
        )
        - COALESCE(
            r."QuantityReceived",
            0
        )
    ) AS "QtyAwaiting",

    p."Id",
    p."ImportId",
    p."VendorID",
    p."Line",
    p."PODate",
    p."SupplierName",
    p."ALSItem#",
    p."SupplItem#",
    p."ItemDescrip",
    p."UnitPrice",
    p."Curr",
    p."UOM",
    p."OrdAmt",
    p."RcvQty",
    p."RcvAmt",
    p."InvQty",
    p."InvAmt",
    p."DelivDate",
    p."Requestor",
    p."ReqNum",
    p."Buyer",
    p."HdrStat",
    p."LineStat",
    p."Location",
    p."Dept",
    p."NtrlAcct",
    p."ShipToLocation",
    p."CEPNum",
    p."DocStyle",
    p."PayGroup",
    p."SupplSite",
    p."RcvAmtLessInvAmt",
    p."RcvQtyLessInvQty",
    p."addl_info_key"

FROM Pending AS p

LEFT JOIN received_totals AS r
    ON r."ProductName" = p."ProductName"
   AND r."PONumber" = p."PONum"
"""

CREATE_PENDING_AWAITING_VIEW_SQL = """
CREATE VIEW PendingAwaiting AS
SELECT *
FROM PendingReceipts
WHERE "QtyAwaiting" > 0
"""


CREATE_PENDING_RECEIVED_COMPLETELY_VIEW_SQL = """
CREATE VIEW PendingReceivedCompletely AS
SELECT *
FROM PendingReceipts
WHERE "QtyAwaiting" <= 0
"""

def _connect():
    """
    Open a database connection using the existing DB helper.
    """
    conn = DB.connect(DB.get_db_path())
    conn.row_factory = sqlite3.Row

    # Ensure SQLite enforces foreign-key constraints.
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


def pending_table_exists():
    """
    Return True when the Pending table exists.
    """
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT 1
            FROM sqlite_master
            WHERE type = 'table'
              AND name = 'Pending'
            """
        ).fetchone()

    return row is not None

def initialize_pending_tables():
    """
    Create the Pending tables, indexes, and reporting views.
    """
    with _connect() as conn:
        conn.execute(CREATE_IMPORTS_SQL)
        conn.execute(CREATE_PENDING_SQL)

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
                ux_pending_imports_data_hash
            ON PendingImports (DataHash)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_pending_import_id
            ON Pending (ImportId)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_pending_product_name
            ON Pending (ProductName)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_pending_vendor_id
            ON Pending (VendorID)
            """
        )

        # Drop dependent views first, then the base view.
        conn.execute(
            """
            DROP VIEW IF EXISTS PendingAwaiting
            """
        )

        conn.execute(
            """
            DROP VIEW IF EXISTS PendingReceivedCompletely
            """
        )

        conn.execute(
            """
            DROP VIEW IF EXISTS PendingReceipts
            """
        )

        conn.execute(CREATE_PENDING_RECEIPTS_VIEW_SQL)
        conn.execute(CREATE_PENDING_AWAITING_VIEW_SQL)
        conn.execute(CREATE_PENDING_RECEIVED_COMPLETELY_VIEW_SQL)

def reset_pending_tables():
    """
    Delete and recreate the Pending tables.

    Use only during development when existing pending data may be
    discarded.
    """
    with _connect() as conn:
        conn.execute("DROP TABLE IF EXISTS Pending")
        conn.execute("DROP TABLE IF EXISTS PendingImports")

    initialize_pending_tables()


def _read_source_rows(file_path):
    """
    Read headers and rows from CSV or Excel.

    For Excel files, the active worksheet is used.
    """
    path = Path(file_path)
    extension = path.suffix.lower()

    if extension == ".csv":
        with path.open(
            "r",
            encoding="utf-8-sig",
            newline="",
        ) as handle:
            reader = csv.reader(handle)

            try:
                headers = next(reader)
            except StopIteration as error:
                raise ValueError(
                    "The CSV file is empty."
                ) from error

            rows = list(reader)

    elif extension in {".xlsx", ".xlsm"}:
        try:
            from openpyxl import load_workbook
        except ImportError as error:
            raise RuntimeError(
                "Excel imports require openpyxl."
            ) from error

        workbook = load_workbook(
            filename=path,
            read_only=True,
            data_only=True,
        )

        try:
            sheet = workbook.active
            iterator = sheet.iter_rows(values_only=True)

            try:
                headers = list(next(iterator))
            except StopIteration as error:
                raise ValueError(
                    "The Excel worksheet is empty."
                ) from error

            rows = [list(row) for row in iterator]

        finally:
            workbook.close()

    else:
        raise ValueError(
            f"Unsupported file type: {extension}"
        )

    return headers, rows


def _normalize_headers(headers):
    """
    Normalize source headers to SOURCE_COLUMNS.
    """
    lookup = {
        name.strip().lower(): name
        for name in SOURCE_COLUMNS
    }

    normalized = []

    for header in headers:
        key = str(header).strip().lower()
        normalized.append(lookup.get(key))

    return normalized


def _is_empty_item_description(value):
    return value is None or str(value).strip() == ""


def _is_zero_quantity(value):
    if value is None:
        return False

    text = str(value).strip()

    if not text:
        return False

    try:
        return Decimal(text) == 0
    except InvalidOperation:
        return False


def _clean_rows(headers, rows):
    """
    Align source rows to SOURCE_COLUMNS.

    Processing stops at the first blank ItemDescrip.
    Rows with a zero OrdQty are ignored.
    Rows with a non-matching ShipToLocation are ignored.
    """
    normalized = _normalize_headers(headers)

    positions = {}

    for index, name in enumerate(normalized):
        if name is not None and name not in positions:
            positions[name] = index

    item_description_position = positions.get("ItemDescrip")

    if item_description_position is None:
        raise ValueError(
            'The source file must contain an "ItemDescrip" column.'
        )

    ship_to_location_position = positions.get("ShipToLocation")

    if ship_to_location_position is None:
        raise ValueError(
            'The source file must contain a "ShipToLocation" column.'
        )

    order_quantity_position = positions.get("OrdQty")

    if order_quantity_position is None:
        raise ValueError(
            'The source file must contain an "OrdQty" column.'
        )

    cleaned = []

    for row in rows:
        if (
            item_description_position >= len(row)
            or _is_empty_item_description(
                row[item_description_position]
            )
        ):
            break

        if not any(
            str(value).strip()
            for value in row
            if value is not None
        ):
            continue

        if (
            order_quantity_position < len(row)
            and _is_zero_quantity(
                row[order_quantity_position]
            )
        ):
            continue

        ship_to_location = row[ship_to_location_position]

        if (
            ship_to_location is None
            or str(ship_to_location).strip()
            != ALLOWED_SHIP_TO_LOCATION
        ):
            continue

        values = []

        for name in SOURCE_COLUMNS:
            position = positions.get(name)

            if position is None or position >= len(row):
                values.append("")
                continue

            value = row[position]

            if value is None:
                values.append("")
                continue

            text = str(value).strip()

            if name == "UnitPrice":
                try:
                    price = Decimal(text)

                    if price < 0:
                        price = Decimal("0")

                    values.append(str(price))

                except (InvalidOperation, ValueError):
                    values.append("0")

            else:
                values.append(text)
        cleaned.append(tuple(values))

    return cleaned


def _calculate_data_hash(rows):
    payload = json.dumps(
        rows,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(
        payload.encode("utf-8")
    ).hexdigest()


def _validate_resolved_row(resolved, row_dict):
    """
    Validate the result returned by the controller resolver.
    """
    if not isinstance(resolved, dict):
        raise ValueError(
            "The product/vendor resolver must return a dictionary."
        )

    product_name = str(
        resolved.get("ProductName", "")
        or ""
    ).strip()

    vendor_id = resolved.get("VendorID")

    if not product_name:
        raise ValueError(
            "Every imported purchase order must have a product. "
            f"PO {row_dict.get('PONum')} "
            f"(line {row_dict.get('Line')}) has no product."
        )

    if vendor_id is None:
        raise ValueError(
            "Every imported purchase order must have a vendor. "
            f"PO {row_dict.get('PONum')} "
            f"(line {row_dict.get('Line')}) has no vendor."
        )

    try:
        vendor_id = int(vendor_id)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "The resolved vendor ID is invalid."
        ) from error

    if vendor_id <= 0:
        raise ValueError(
            "The resolved vendor ID is invalid."
        )

    return product_name, vendor_id


def import_pending(file_path, resolve_product_name):
    """
    Import purchase orders in one transaction.

    resolve_product_name must return:

        {
            "ProductName": <existing product name>,
            "VendorID": <ProductVendorDetails.id>,
        }

    It may return SKIP_ORDER to ignore the source row.

    Returning None or raising an exception rolls back the import.
    """
    path = Path(file_path)

    if not path.exists():
        raise ValueError(
            f"File not found: {file_path}"
        )

    headers, rows = _read_source_rows(file_path)
    cleaned_rows = _clean_rows(headers, rows)

    if not cleaned_rows:
        raise ValueError(
            "The source file has no data rows to import."
        )

    data_hash = _calculate_data_hash(cleaned_rows)

    initialize_pending_tables()

    imported_at = datetime.now().isoformat(
        timespec="seconds"
    )


    quoted_columns = ", ".join(
        f'"{name}"'
        for name in SOURCE_COLUMNS
    )

    placeholders = ", ".join(
        "?"
        for _ in SOURCE_COLUMNS
    )

    insert_sql = f"""
        INSERT INTO Pending (
            ImportId,
            "ProductName",
            "VendorID",
            {quoted_columns}
        )
        VALUES (
            ?,
            ?,
            ?,
            {placeholders}
        )
    """

    with _connect() as conn:
        existing_import = conn.execute(
            """
            SELECT ImportId, SourceFile
            FROM PendingImports
            WHERE DataHash = ?
            LIMIT 1
            """,
            (data_hash,),
        ).fetchone()

        if existing_import is not None:
            raise ValueError(
                "This purchase-order file has already been imported. "
                f"Existing import ID: "
                f"{existing_import['ImportId']} "
                f"({existing_import['SourceFile']})."
            )

        cursor = conn.execute(
            """
            INSERT INTO PendingImports (
                SourceFile,
                ImportedAt,
                DataHash
            )
            VALUES (?, ?, ?)
            """,
            (
                path.name,
                imported_at,
                data_hash,
            ),
        )

        import_id = cursor.lastrowid
        inserted_ids = []

        for row in cleaned_rows:
            row_dict = dict(
                zip(SOURCE_COLUMNS, row)
            )

            resolved = resolve_product_name(
                row=row_dict,
                conn=conn,
            )

            if resolved == SKIP_ORDER:
                continue

            if resolved is None:
                raise ValueError(
                    "The purchase-order import was cancelled."
                )

            product_name, vendor_id = (
                _validate_resolved_row(
                    resolved,
                    row_dict,
                )
            )

            row_cursor = conn.execute(
                insert_sql,
                (
                    import_id,
                    product_name,
                    vendor_id,
                    *row,
                ),
            )

            inserted_ids.append(
                row_cursor.lastrowid
            )

        if not inserted_ids:
            raise ValueError(
                "No purchase-order rows were imported."
            )

    return import_id, inserted_ids


def get_import_history():
    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT ImportId
            FROM PendingImports
            ORDER BY ImportId DESC
            """
        ).fetchall()

    return [
        row["ImportId"]
        for row in rows
    ]


def get_rows_for_import(import_id):
    if import_id is None:
        return []

    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM Pending
            WHERE ImportId = ?
            ORDER BY Id ASC
            """,
            (import_id,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_pending_ids_for_import(import_id):
    if import_id is None:
        return []

    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT Id
            FROM Pending
            WHERE ImportId = ?
            ORDER BY Id ASC
            """,
            (import_id,),
        ).fetchall()

    return [
        row["Id"]
        for row in rows
    ]


def undo_import(import_id):
    if import_id is None:
        raise ValueError(
            "No import_id was provided."
        )

    with _connect() as conn:
        conn.execute(
            """
            DELETE FROM Pending
            WHERE ImportId = ?
            """,
            (import_id,),
        )

        conn.execute(
            """
            DELETE FROM PendingImports
            WHERE ImportId = ?
            """,
            (import_id,),
        )


def get_row(pending_id):
    if pending_id is None:
        return None

    initialize_pending_tables()

    with _connect() as conn:
        row = conn.execute(
            """
            SELECT *
            FROM Pending
            WHERE Id = ?
            LIMIT 1
            """,
            (pending_id,),
        ).fetchone()

    return dict(row) if row is not None else None


def get_active_pending():
    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM Pending
            ORDER BY Id DESC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_waiting_purchase_orders():
    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                Id,
                "ProductName",
                "PONum",
                "OrdQty",
                "Line",
                SupplierName,
                ItemDescrip,
                VendorID
            FROM Pending
            ORDER BY Id DESC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_waiting_purchase_orders_by_description(
    item_description,
):
    if not item_description:
        return []

    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                Id,
                "ProductName",
                "PONum",
                "OrdQty",
                "Line",
                PODate,
                SupplierName,
                ItemDescrip,
                UnitPrice,
                Curr,
                UOM,
                Requestor,
                ReqNum,
                Buyer,
                Location,
                Dept,
                VendorID
            FROM Pending
            WHERE TRIM(ItemDescrip) =
                  TRIM(?) COLLATE NOCASE
            ORDER BY Id DESC
            """,
            (item_description,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]

def get_pending_receipts():
    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                "ProductName",
                "PONum",
                "QuantityReceived",
                "OrdQty",
                "QtyAwaiting"
            FROM PendingReceipts
            ORDER BY
                "ProductName",
                "PONum"
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]

def get_awaiting_purchase_orders_by_product_name(
    product_name,
):
    if not product_name:
        return []

    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                Id,
                "ProductName",
                "PONum",
                "OrdQty",
                "QuantityReceived",
                "QtyAwaiting",
                "Line",
                PODate,
                SupplierName,
                ItemDescrip,
                UnitPrice,
                Curr,
                UOM,
                Requestor,
                ReqNum,
                Buyer,
                Location,
                Dept,
                VendorID
            FROM PendingAwaiting
            WHERE TRIM("ProductName") =
                  TRIM(?) COLLATE NOCASE
            ORDER BY Id DESC
            """,
            (product_name,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]
