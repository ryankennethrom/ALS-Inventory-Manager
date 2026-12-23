from .VendorsModel import VendorsModel
from .VendorsView import VendorsView
from decimal import Decimal, InvalidOperation

class Vendors:
    """
    Singleton controller for vendor recommendations.

    The parent window is optional when the singleton is created.
    A parent must be available before displaying a Tkinter dialog.
    """

    _instance = None

    def __new__(cls, parent=None):
        if cls._instance is None:
            cls._instance = super().__new__(cls)

        return cls._instance

    def __init__(self, parent=None):
        # Prevent reinitializing the singleton.
        if getattr(self, "_initialized", False):
            if parent is not None:
                self.set_parent(parent)
            return

        self.model = VendorsModel()
        self.parent = None
        self.view = None

        self._initialized = True

        if parent is not None:
            self.set_parent(parent)

    @classmethod
    def get_instance(cls, parent=None):
        """
        Return the shared Vendors instance.

        Examples:

            vendors = Vendors.get_instance()

        Or:

            vendors = Vendors.get_instance(parent)
        """
        instance = cls(parent)

        if parent is not None:
            instance.set_parent(parent)

        return instance

    def set_parent(self, parent):
        """
        Set or replace the Tkinter parent used by VendorsView.
        """
        if parent is None:
            return

        self.parent = parent

        if self.view is None:
            self.view = VendorsView(parent)
        else:
            self.view.parent = parent

    def _require_view(self, parent=None):
        """
        Ensure that the controller has a usable VendorsView.
        """
        if parent is not None:
            self.set_parent(parent)

        if self.view is None:
            raise RuntimeError(
                "A parent window is required before displaying "
                "a vendor dialog."
            )

        if self.parent is None or not self.parent.winfo_exists():
            raise RuntimeError(
                "The Vendors parent window no longer exists."
            )

        return self.view

    @classmethod
    def reset_instance(cls):
        """
        Reset the singleton, primarily for tests or application shutdown.
        """
        cls._instance = None

    def show_vendor_recommendations(
        self,
        product_name,
        vendor_number,
        parent=None,
    ):
        matching_vendor = self.model.get_matching_vendor(
            product_name,
            vendor_number,
        )

        if matching_vendor is not None:
            return {
                "Response": "Vendor Matched",
                "VendorId": matching_vendor["id"],
            }

        records = self.model.get_vendors_for_product(
            product_name,
        )

        view = self._require_view(parent)

        return view.show_vendor_recommendations(
            product_name,
            vendor_number,
            records,
        )

    def show_matching_po_vendors(
        self,
        product_name,
        po_vendor,
        parent=None,
    ):
        matching_vendor = self.model.get_matching_vendor(
            product_name,
            po_vendor,
        )

        if matching_vendor is not None:
            return {
                "Response": "Vendor Matched",
                "VendorId": matching_vendor["id"],
            }

        records = self.model.get_vendors_for_product(
            product_name,
        )

        view = self._require_view(parent)

        return view.show_matching_po_vendors(
            product_name,
            po_vendor,
            records,
        )

    def resolve_pending_vendor(
    self,
    product_name,
    supplier_name,
    pending_row,
    parent=None,
    conn=None,
):
        """
        Resolve the vendor ID and reconcile its details with the order.

        Returns an ID, or None when the user cancels. Database changes
        use the supplied connection and are committed by its owner.
        """
        product_name = str(product_name or "").strip()
        supplier_name = str(supplier_name or "").strip()

        if not product_name or not supplier_name:
            return None

        vendor_id = self.model.get_vendor_detail_id(
            supplier_name=supplier_name,
            product_name=product_name,
            conn=conn,
        )

        if vendor_id is None:
            response = self.show_matching_po_vendors(
                product_name=product_name,
                po_vendor=supplier_name,
                parent=parent,
            )
            response_type = response.get("Response")

            if response_type in {"Vendor Selected", "Vendor Matched"}:
                vendor_id = response.get("VendorId")

                if vendor_id is None:
                    raise ValueError("The selected vendor has no ID.")

            elif response_type == "New Vendor":
                vendor_id = self.model.create_vendor_detail(
                    product_name=product_name,
                    price=pending_row.get("UnitPrice"),
                    als_item_number=pending_row.get("ALSItem#"),
                    vendor_number=supplier_name,
                    vendor_item_number=pending_row.get("SupplItem#"),
                    conn=conn,
                )

            else:
                return None

        return self.reconcile_pending_vendor(
            vendor_id=vendor_id,
            product_name=product_name,
            supplier_name=supplier_name,
            pending_row=pending_row,
            parent=parent,
            conn=conn,
        )

    @staticmethod
    def _normalize_vendor_value(value):
        """
        Normalize values for comparison while preserving the original
        values for display and database updates.
        """
        if value is None:
            return ""

        return str(value).strip().casefold()


    def _get_pending_vendor_values(
        self,
        product_name,
        supplier_name,
        pending_row,
    ):
        """
        Convert pending-order fields to ProductVendorDetails fields.
        """
        return {
            "ProductName": product_name,
            "Price": pending_row.get("UnitPrice"),
            "AlsItemNumber": pending_row.get("ALSItem#"),
            "VendorNumber": supplier_name,
            "VendorItemNumber": pending_row.get("SupplItem#"),
        }


    def _get_vendor_changes(
        self,
        existing_vendor,
        pending_vendor_values,
    ):
        """
        Return the fields whose existing values differ from the pending
        purchase-order values.

        Returns:
            list[tuple[str, object, object]]:
                (display label, existing value, pending value)
        """
        fields = (
            ("ProductName", "Product Name"),
            ("Price", "Price"),
            ("AlsItemNumber", "ALS Item Number"),
            ("VendorNumber", "Vendor Number"),
            ("VendorItemNumber", "Vendor Item Number"),
        )

        changes = []

        for field_name, field_label in fields:
            existing_value = existing_vendor.get(field_name)
            pending_value = pending_vendor_values.get(field_name)

            if (
                self._normalize_vendor_value(existing_value)
                != self._normalize_vendor_value(pending_value)
            ):
                changes.append(
                    (
                        field_label,
                        existing_value,
                        pending_value,
                    )
                )

        return changes

    def _update_selected_vendor_if_requested(
    self,
    vendor_id,
    product_name,
    pending_row,
    parent=None,
    conn=None,
):
        """
        Compare the selected vendor detail against the pending order.

        If differences exist, ask the user which value to retain for
        each field and update ProductVendorDetails accordingly.
        """
        existing_vendor = self.model.get_vendor_detail_by_id(
            vendor_id=vendor_id,
            conn=conn,
        )

        if existing_vendor is None:
            raise ValueError(
                f"ProductVendorDetails row {vendor_id} was not found."
            )

        proposed_values = {
            "ProductName": product_name,
            "Price": pending_row.get("UnitPrice"),
            "AlsItemNumber": pending_row.get("ALSItem#"),
            "VendorNumber": pending_row.get("SupplierName"),
            "VendorItemNumber": pending_row.get("SupplItem#"),
        }

        changes = []

        for field, new_value in proposed_values.items():
            old_value = existing_vendor.get(field)

            if not self._vendor_values_equal(
                old_value,
                new_value,
            ):
                changes.append(
                    {
                        "field": field,
                        "old_value": old_value,
                        "new_value": new_value,
                    }
                )
        
        if not changes:
            return int(vendor_id)

        selected_values = self.view.ask_update_vendor_details(
            changes=changes,
            parent=parent,
        )

        if selected_values is None:
            # The user cancelled the update dialog. Keep the selected
            # vendor unchanged and continue using it.
            return int(vendor_id)

        final_values = dict(proposed_values)

        for field, selected_value in selected_values.items():
            final_values[field] = selected_value

        self.model.update_vendor_detail(
            vendor_id=vendor_id,
            product_name=final_values["ProductName"],
            price=final_values["Price"],
            als_item_number=final_values["AlsItemNumber"],
            vendor_number=final_values["VendorNumber"],
            vendor_item_number=final_values["VendorItemNumber"],
            conn=conn,
        )

        return int(vendor_id)
    
    def reconcile_pending_vendor(
    self,
    vendor_id,
    product_name,
    supplier_name,
    pending_row,
    parent=None,
    conn=None,
):
        """
        Compare a ProductVendorDetails row with a pending order.

        Prompt only when at least one field differs. Return the vendor ID
        on success, or None if the user cancels the update dialog.
        """
        current = self.model.get_vendor_detail_by_id(
            vendor_id=vendor_id,
            conn=conn,
        )

        if current is None:
            raise ValueError(
                f"ProductVendorDetails ID {vendor_id} no longer exists."
            )

        proposed = {
            "ProductName": product_name,
            "Price": pending_row.get("UnitPrice"),
            "AlsItemNumber": pending_row.get("ALSItem#"),
            "VendorNumber": supplier_name,
            "VendorItemNumber": pending_row.get("SupplItem#"),
        }

        def comparable(value):
            # Treat None and an empty/whitespace-only value as equivalent.
            return "" if value is None else str(value).strip()

        changes = [
            {
                "field": field,
                "old_value": current[field],
                "new_value": new_value,
            }
            for field, new_value in proposed.items()
            if not self._vendor_values_equal(
                current.get(field),
                new_value,
            )
        ]

        if not changes:
            return int(vendor_id)

        view = self._require_view(parent)

        pending_row = dict(pending_row or {})
        pending_row.setdefault("ProductName", product_name)

        selected_values = view.ask_update_vendor_details(
            changes=changes,
            pending_row=pending_row,
            parent=parent,
        )

        if selected_values is None:
            # Cancellation must abort the enclosing import transaction.
            return None

        final_values = {
            field: selected_values.get(field, current[field])
            for field in proposed
        }

        # Skip the database update when the user kept every old value.
        if any(
            not self._vendor_values_equal(
                current.get(field),
                final_values.get(field),
            )
            for field in proposed
        ):
            self.model.update_vendor_detail(
                vendor_id=vendor_id,
                product_name=final_values["ProductName"],
                price=final_values["Price"],
                als_item_number=final_values["AlsItemNumber"],
                vendor_number=final_values["VendorNumber"],
                vendor_item_number=final_values["VendorItemNumber"],
                conn=conn,
            )

        return int(vendor_id)

    @staticmethod
    def _vendor_values_equal(left, right):
        print(f"{left} -> {right}")
        if left is None and right is None:
            return True

        left_text = "" if left is None else str(left).strip()
        right_text = "" if right is None else str(right).strip()

        if not left_text and not right_text:
            return True

        try:
            return Decimal(left_text) == Decimal(right_text)
        except (InvalidOperation, ValueError):
            return left_text.casefold() == right_text.casefold()

