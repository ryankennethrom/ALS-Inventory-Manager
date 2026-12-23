import threading

from ProductsMVC.Products import Products
from VendorsMVC.Vendors import Vendors

from . import PendingDB
from .PendingModel import PendingModel
from .PendingView import PendingView


class PendingOrders:
    """
    Singleton controller and entry point for pending orders.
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

        # Parent is intentionally optional here. It will be assigned
        # when a vendor dialog must be displayed.
        self.vendors = Vendors.get_instance()

    def create_pending_tab(self, notebook):
        return self.view.create_pending_tab(notebook)
    
    def import_pending(self, file_path):
        """
        Import purchase orders.

        Each row must resolve to both:
            ProductName
            VendorID

        Skipped rows are ignored. Any cancellation or failure rolls
        back the complete import.
        """
        import_id, _ = self.model.import_pending(
            file_path,
            self._resolve_product_name,
        )

        self.refresh_pending_tab()

        return import_id

    def _resolve_product_name(self, row, conn):
        """
        Resolve ProductName and VendorID for one source row.

        Returns:
            dict:
                {
                    "ProductName": str,
                    "VendorID": int,
                }

            PendingDB.SKIP_ORDER:
                Ignore this row.

            None:
                Cancel the import.
        """
        item_description = row.get(
            "ItemDescrip"
        )

        product_name = (
            self.products
            .get_product_name_by_item_description(
                item_description
            )
        )

        if not product_name:
            product_name = self.view.ask_for_product_name(
                pending_row=row,
                conn=conn,
                product_names=self.get_product_names(),
            )

        if product_name is None:
            raise ValueError(
                "The purchase-order import was cancelled."
            )

        if product_name == PendingDB.SKIP_ORDER:
            return PendingDB.SKIP_ORDER

        product_name = str(
            product_name
        ).strip()

        if not product_name:
            raise ValueError(
                "A product name is required."
            )

        vendor_id = (
            self.vendors
            .resolve_pending_vendor(
                product_name=product_name,
                supplier_name=row.get(
                    "SupplierName"
                ),
                pending_row=row,
                parent=self.view.tab,
                conn=conn,
            )
        )

        if vendor_id is None:
            raise ValueError(
                "The purchase-order import was cancelled "
                "because no vendor was selected."
            )

        return {
            "ProductName": product_name,
            "VendorID": int(vendor_id),
        }

    def get_import_history(self):
        return self.model.get_import_history()

    def undo_import(self, import_id):
        result = self.model.undo_import(
            import_id
        )

        if result:
            self.refresh_pending_tab()

        return result

    def refresh_pending_tab(self):
        self.view.refresh_pending_tab()

    def get_row(self, pending_id):
        return self.model.get_row(
            pending_id
        )

    def get_po_recommendation(self, product_name):
        """
        Look up awaiting purchase orders for a product.

        Matching is done on ProductName against the PendingAwaiting
        view. When no awaiting order matches, the transaction is
        logged with no PO reference.
        """
        matching_records = (
            self.model
            .get_awaiting_purchase_orders_by_product_name(
                product_name
            )
        )

        if not matching_records:
            return {
                "Response": "Log with No PO reference",
            }

        return (
            self.view
            .show_matching_po_popup(
                product_name,
                None,
                matching_records,
            )
        )


    def get_po_recommendations(self, product_name):
        return self.get_po_recommendation(
            product_name
        )

    def get_product_names(self):
        return self.products.get_product_names()

    def create_product_from_pending_order(
        self,
        conn,
        product_name,
        unit_of_measure,
        item_description,
        station,
        is_consumable,
        low_supply_count,
        emergency_count,
        is_discontinued,
    ):
        """
        Create a product using the import transaction connection.

        The product remains part of the same transaction as the
        pending row.
        """
        return self.products.model.create_product(
            product_name=product_name,
            unit_of_measure=unit_of_measure,
            item_description=item_description,
            station=station,
            conn=conn,
            is_consumable=is_consumable,
            low_supply_count=low_supply_count,
            emergency_count=emergency_count,
            is_discontinued=is_discontinued,
        )

    def find_vendor_id_for_pending_order(
    self,
    supplier_name,
    product_name,
    conn=None,
):
        """
        Automatically resolve ProductVendorDetails.id using:

            SupplierName -> VendorNumber
            ProductName  -> ProductName

        This method performs only the automatic lookup. It does not open
        a dialog when no match exists.

        Returns:
            int | None:
                The matching ProductVendorDetails.id, or None when no
                exact match exists.
        """
        supplier_name = str(supplier_name or "").strip()
        product_name = str(product_name or "").strip()

        if not supplier_name or not product_name:
            return None

        vendor_id = self.vendors.model.get_vendor_detail_id(
            supplier_name=supplier_name,
            product_name=product_name,
            conn=conn,
        )

        if vendor_id is None:
            return None

        return int(vendor_id)

    def resolve_vendor_id_for_pending_order(
    self,
    product_name,
    supplier_name,
    pending_row,
    parent=None,
    conn=None,
):
        """
        Resolve or create the ProductVendorDetails row for a pending order.
        """
        return self.vendors.resolve_pending_vendor(
            product_name=product_name,
            supplier_name=supplier_name,
            pending_row=pending_row,
            parent=parent,
            conn=conn,
        )
