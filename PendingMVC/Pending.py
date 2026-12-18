import threading

from ProductsMVC.Products import Products

from .PendingModel import PendingModel
from .PendingView import PendingView


class PendingOrders:
    """
    Controller and singleton entry point for pending orders.

    Use PendingOrders() to obtain the shared instance.
    """

    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    instance = super().__new__(cls)
                    instance._initialized = False
                    cls._instance = instance

        return cls._instance

    def __init__(self):
        if getattr(self, "_initialized", False):
            return

        self._initialized = True

        self.model = PendingModel()
        self.view = PendingView(self)
        self.products = Products()

    def create_pending_tab(self, notebook):
        """
        Create the Purchase Orders tab in a ttk.Notebook.
        """
        return self.view.create_pending_tab(notebook)

    def import_pending(self, file_path: str):
        """
        Import pending orders and refresh the tab afterward.
        """
        result = self.model.import_pending(file_path)
        self.refresh_pending_tab()
        return result

    def get_import_history(self):
        """
        Return import IDs, newest first.
        """
        return self.model.get_import_history()

    def undo_import(self, import_id):
        """
        Undo an import and refresh the tab if successful.
        """
        result = self.model.undo_import(import_id)

        if result:
            self.refresh_pending_tab()

        return result

    def refresh_pending_tab(self):
        """
        Reload the orders displayed in the Purchase Orders tab.
        """
        self.view.refresh_pending_tab()

    def get_row(self, pending_id):
        """
        Return one Pending row as a dictionary.

        Returns:
            dict | None:
                A dictionary in the form:
                {"Field Name": "Value"}
        """
        return self.model.get_row(pending_id)

    def get_po_recommendation(self, product_name):
        """
        Recommend a purchase order for a product.

        Returns:
            dict:
                {
                    "Response": "PO selected",
                    "PendingId": <int>,
                }

                or:

                {
                    "Response": "Log with No PO reference",
                }

                or:

                {
                    "Response": "Cancelled",
                }
        """
        item_description = (
            self.products.get_product_item_description(
                product_name
            )
        )

        if item_description:
            matching_records = (
                self.model
                .get_waiting_purchase_orders_by_description(
                    item_description
                )
            )

            if matching_records:
                return self.view.show_matching_po_popup(
                    product_name,
                    item_description,
                    matching_records,
                )

        records = (
            self.model.get_waiting_purchase_orders()
        )

        return self.view.show_po_recommendations_popup(
            product_name,
            records,
            item_description,
        )

    def get_po_recommendations(self, product_name):
        """
        Compatibility alias for get_po_recommendation.
        """
        return self.get_po_recommendation(product_name)