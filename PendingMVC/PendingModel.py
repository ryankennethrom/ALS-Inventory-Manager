import os

from . import PendingDB


class PendingModel:
    """
    Data layer for pending orders.

    Owns database access and file validation.
    Contains no UI code.
    """

    SUPPORTED_EXTENSIONS = (
        ".csv",
        ".xlsx",
        ".xlsm",
        ".xls",
    )

    def import_pending(
        self,
        file_path,
        resolve_product_name,
    ):
        if not file_path:
            raise ValueError(
                "No file path was provided."
            )

        if not os.path.exists(file_path):
            raise ValueError(
                f"File not found: {file_path}"
            )

        extension = os.path.splitext(
            file_path
        )[1].lower()

        if extension not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type: {extension}"
            )

        return PendingDB.import_pending(
            file_path,
            resolve_product_name,
        )

    def get_rows_for_import(self, import_id):
        if import_id is None:
            return []

        try:
            return PendingDB.get_rows_for_import(
                import_id
            )
        except Exception as error:
            print(
                f"Failed to read rows for import "
                f"{import_id}: {error}"
            )
            return []

    def get_pending_ids_for_import(self, import_id):
        if import_id is None:
            return []

        try:
            return PendingDB.get_pending_ids_for_import(
                import_id
            )
        except Exception as error:
            print(
                f"Failed to read pending IDs for import "
                f"{import_id}: {error}"
            )
            return []

    def set_status(self, pending_id, status):
        try:
            PendingDB.set_status(
                pending_id,
                status,
            )
            return True
        except Exception as error:
            print(
                f"Failed to set status for "
                f"{pending_id}: {error}"
            )
            return False

    def get_import_history(self):
        try:
            return PendingDB.get_import_history()
        except Exception as error:
            print(
                f"Failed to read import history: {error}"
            )
            return []

    def undo_import(self, import_id):
        if import_id is None:
            return False

        try:
            PendingDB.undo_import(import_id)
            return True
        except Exception as error:
            print(
                f"Failed to undo import "
                f"{import_id}: {error}"
            )
            return False

    def get_row(self, pending_id):
        if pending_id is None:
            return None

        try:
            return PendingDB.get_row(
                pending_id
            )
        except Exception as error:
            print(
                f"Failed to read pending row "
                f"{pending_id}: {error}"
            )
            return None

    def get_active_pending(self):
        try:
            return PendingDB.get_active_pending()
        except Exception as error:
            print(
                "Failed to read active pending orders: "
                f"{error}"
            )
            return []

    def get_waiting_purchase_orders(self):
        try:
            return PendingDB.get_waiting_purchase_orders()
        except Exception as error:
            print(
                "Failed to read waiting purchase orders: "
                f"{error}"
            )
            return []

    def get_waiting_purchase_orders_by_description(
        self,
        item_description,
    ):
        try:
            return (
                PendingDB
                .get_waiting_purchase_orders_by_description(
                    item_description
                )
            )
        except Exception as error:
            print(
                "Failed to read matching waiting "
                f"purchase orders: {error}"
            )
            return []

    def get_awaiting_purchase_orders_by_product_name(
    self,
    product_name,
):
        try:
            return (
                PendingDB
                .get_awaiting_purchase_orders_by_product_name(
                    product_name
                )
            )
        except Exception as error:
            print(
                "Failed to read awaiting purchase orders "
                f"for {product_name}: {error}"
            )
            return []
