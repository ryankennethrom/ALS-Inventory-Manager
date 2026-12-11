import os

from . import PendingDB


class PendingModel:
    """
    Data layer for pending orders.

    Owns all database access and file validation.
    Contains no UI code.
    """

    SUPPORTED_EXTENSIONS = (
        ".csv",
        ".xlsx",
        ".xlsm",
        ".xls",
    )

    def import_pending(self, file_path: str):
        """
        Import pending orders from a CSV or Excel file.

        Returns:
            int: The new ImportId.

        Raises:
            ValueError: When the file is invalid or already imported.
        """
        if not file_path:
            raise ValueError("No file path was provided.")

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

        return PendingDB.import_pending(file_path)

    def get_import_history(self):
        """
        Return a list of unique import IDs, newest first.
        """
        try:
            return PendingDB.get_import_history()

        except Exception as error:
            print(
                f"Failed to read import history: {error}"
            )
            return []

    def undo_import(self, import_id) -> bool:
        """
        Undo a previous import by its ImportId.
        """
        if import_id is None:
            print("No import_id was provided.")
            return False

        try:
            PendingDB.undo_import(import_id)
            return True

        except Exception as error:
            print(
                f"Failed to undo import {import_id}: {error}"
            )
            return False

    def get_row(self, pending_id):
        """
        Return one Pending row as a dictionary.

        Returns:
            dict | None: The row, or None if not found.
        """
        if pending_id is None:
            return None

        try:
            return PendingDB.get_row(pending_id)

        except Exception as error:
            print(
                f"Failed to read pending row {pending_id}: "
                f"{error}"
            )
            return None

    def get_active_pending(self):
        """
        Return active pending-order rows as dictionaries.
        """
        try:
            return PendingDB.get_active_pending()

        except Exception as error:
            print(
                "Failed to read active pending orders: "
                f"{error}"
            )
            return []

    def get_waiting_purchase_orders(self):
        """
        Return all purchase orders waiting to be received.
        """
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
        """
        Return waiting purchase orders matching a description.
        """
        try:
            return (
                PendingDB
                .get_waiting_purchase_orders_by_description(
                    item_description
                )
            )

        except Exception as error:
            print(
                "Failed to read matching waiting purchase orders: "
                f"{error}"
            )
            return []