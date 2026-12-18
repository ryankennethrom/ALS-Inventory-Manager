import csv
import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from decimal import Decimal, InvalidOperation
import DB


# Exact headers from the source export, in source order.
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

ALLOWED_SHIP_TO_LOCATION = (
    "CA AB Edmonton 9450 17th Ave NW EMAM"
)

# Allowed values for Pending.Status.
STATUS_WAITING = "Waiting to be received"
STATUS_RECEIVED = "Received"
STATUS_CANCELLED = "Cancelled"

VALID_STATUSES = (
    STATUS_WAITING,
    STATUS_RECEIVED,
    STATUS_CANCELLED,
)


CREATE_PENDING_SQL = """
CREATE TABLE IF NOT EXISTS Pending (
    Id INTEGER PRIMARY KEY AUTOINCREMENT,
    Status TEXT NOT NULL DEFAULT 'Waiting to be received'
        CHECK (
            Status IN (
                'Waiting to be received',
                'Received',
                'Cancelled'
            )
        ),
    ImportedAt TEXT NOT NULL,
    StatusChangedAt TEXT,
    ImportId INTEGER NOT NULL,

    "PONum" TEXT,
    "Line" TEXT,
    "PODate" TEXT,
    "SupplierName" TEXT,
    "ALSItem#" TEXT,
    "SupplItem#" TEXT,
    "ItemDescrip" TEXT,
    "OrdQty" TEXT,
    "UnitPrice" TEXT,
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


def _connect():
    """
    Open a database connection using the existing DB helpers.
    """
    conn = DB.connect(DB.get_db_path())
    conn.row_factory = sqlite3.Row
    return conn


def pending_table_exists() -> bool:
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
    Create the Pending tables and indexes.

    Safe to call repeatedly on a correctly initialized database.
    """
    with _connect() as conn:
        conn.execute(CREATE_IMPORTS_SQL)
        conn.execute(CREATE_PENDING_SQL)

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_pending_import_id
            ON Pending (ImportId)
            """
        )

        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_pending_status
            ON Pending (Status)
            """
        )

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS
                ux_pending_imports_data_hash
            ON PendingImports (DataHash)
            """
        )


def reset_pending_tables():
    """
    Delete and recreate the Pending tables.

    Use only during development when existing pending-order data
    can be discarded.
    """
    with _connect() as conn:
        conn.execute("DROP TABLE IF EXISTS Pending")
        conn.execute("DROP TABLE IF EXISTS PendingImports")

    initialize_pending_tables()


def _read_source_rows(file_path: str):
    """
    Read headers and rows from a CSV or Excel file.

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
            except StopIteration as exc:
                raise ValueError("The CSV file is empty.") from exc

            rows = list(reader)

    elif extension in {".xlsx", ".xlsm"}:
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise RuntimeError(
                "Excel imports require openpyxl."
            ) from exc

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
            except StopIteration as exc:
                raise ValueError(
                    "The Excel worksheet is empty."
                ) from exc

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
    Map source headers to the expected column names.

    Matching is case-insensitive and ignores surrounding whitespace.
    """
    lookup = {
        str(name).strip().lower(): name
        for name in SOURCE_COLUMNS
    }

    normalized = []

    for header in headers:
        key = str(header).strip().lower()
        normalized.append(lookup.get(key))

    return normalized


def _is_empty_item_description(value):
    """
    Return True when ItemDescrip is blank or whitespace-only.
    """
    return value is None or str(value).strip() == ""

def _is_zero_quantity(value):
    """
    Return True when the order quantity is numerically zero.

    Handles values such as:
    - 0
    - "0"
    - "0.0"
    - "0.00"

    Blank or non-numeric values are not treated as zero.
    """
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

    Missing columns are filled with empty strings and extra columns
    are ignored.

    Importing stops at the first row whose ItemDescrip value is empty.

    Only rows whose ShipToLocation value matches
    ALLOWED_SHIP_TO_LOCATION are imported.

    Rows with an OrdQty value of zero are ignored.
    """
    normalized = _normalize_headers(headers)

    positions = {}

    for index, name in enumerate(normalized):
        if name is not None and name not in positions:
            positions[name] = index

    item_description_position = positions.get(
        "ItemDescrip"
    )

    if item_description_position is None:
        raise ValueError(
            'The source file must contain an "ItemDescrip" column.'
        )

    ship_to_location_position = positions.get(
        "ShipToLocation"
    )

    if ship_to_location_position is None:
        raise ValueError(
            'The source file must contain a '
            '"ShipToLocation" column.'
        )

    order_quantity_position = positions.get(
        "OrdQty"
    )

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

        ship_to_location = row[
            ship_to_location_position
        ]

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
            values.append(
                "" if value is None else str(value)
            )

        cleaned.append(tuple(values))

    return cleaned

def _calculate_data_hash(rows):
    """
    Create a stable hash from the cleaned source rows.

    The hash is based on the imported data, not the filename.
    """
    payload = json.dumps(
        rows,
        ensure_ascii=False,
        separators=(",", ":"),
    )

    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def import_pending(file_path: str):
    """
    Import purchase orders from a CSV or Excel file.

    Importing stops at the first row with an empty ItemDescrip value.

    Returns:
        int: The new ImportId.

    Raises:
        ValueError: When the file is empty, unsupported, missing
            ItemDescrip, or already imported.
    """
    path = Path(file_path)

    if not path.exists():
        raise ValueError(f"File not found: {file_path}")

    headers, rows = _read_source_rows(file_path)
    cleaned_rows = _clean_rows(headers, rows)

    if not cleaned_rows:
        raise ValueError(
            "The source file has no data rows to import."
        )

    data_hash = _calculate_data_hash(cleaned_rows)

    initialize_pending_tables()

    imported_at = datetime.now().isoformat(timespec="seconds")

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
            {quoted_columns},
            Status,
            ImportedAt
        )
        VALUES (
            ?,
            {placeholders},
            ?,
            ?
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
                f"Existing import ID: {existing_import['ImportId']} "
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

        conn.executemany(
            insert_sql,
            (
                (
                    import_id,
                    *row,
                    STATUS_WAITING,
                    imported_at,
                )
                for row in cleaned_rows
            ),
        )

    return import_id


def get_import_history():
    """
    Return unique import IDs, newest first.
    """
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


def undo_import(import_id):
    """
    Delete all pending rows created by an import.
    """
    if import_id is None:
        raise ValueError("No import_id was provided.")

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
    """
    Return one Pending row as a dictionary.

    Returns:
        dict:
            A dictionary containing the complete database row.

        None:
            When no matching row exists.
    """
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
    """
    Return pending orders that are still waiting to be received.
    """
    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT *
            FROM Pending
            WHERE Status = ?
            ORDER BY Id DESC
            """,
            (STATUS_WAITING,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_waiting_purchase_orders():
    """
    Return all purchase orders waiting to be received.
    """
    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                Id,
                PONum,
                "Line",
                SupplierName,
                ItemDescrip,
                OrdQty
            FROM Pending
            WHERE Status = ?
            ORDER BY Id DESC
            """,
            (STATUS_WAITING,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_waiting_purchase_orders_by_description(
    item_description,
):
    """
    Return waiting purchase orders whose ItemDescrip matches the
    supplied product description.
    """
    if not item_description:
        return []

    initialize_pending_tables()

    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                Id,
                PONum,
                "Line",
                PODate,
                SupplierName,
                ItemDescrip,
                OrdQty,
                UnitPrice,
                Curr,
                UOM,
                Requestor,
                ReqNum,
                Buyer,
                Location,
                Dept
            FROM Pending
            WHERE Status = ?
              AND TRIM(ItemDescrip) =
                  TRIM(?) COLLATE NOCASE
            ORDER BY Id DESC
            """,
            (
                STATUS_WAITING,
                item_description,
            ),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]
