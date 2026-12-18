from .VendorsModel import VendorsModel
from .VendorsView import VendorsView


class Vendors:
    """
    Controller for vendor recommendations.

    This controller does not create, alter, or migrate the database table.
    """

    def __init__(self, parent):
        """
        Args:
            parent:
                The main Tkinter root or application window.
        """
        self.model = VendorsModel()
        self.view = VendorsView(parent)

    def show_vendor_recommendations(
        self,
        product_name,
        vendor_number,
    ):
        """
        Recommend a vendor for a product.

        First, the existing database is checked for an exact match using:

        - ProductName
        - VendorNumber

        If a match exists, the result is returned immediately:

            {
                "Response": "Vendor Matched",
                "VendorId": <database id>,
            }

        If no match exists, a popup displays all vendors associated with
        the product. The popup returns either:

            {
                "Response": "Vendor Selected",
                "VendorId": <database id>,
            }

        or:

            {
                "Response": "New Vendor",
            }
        """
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

        return self.view.show_vendor_recommendations(
            product_name,
            vendor_number,
            records,
        )

    def show_matching_po_vendors(
    self,
    product_name,
    po_vendor,
    ):
        """
        Recommend a vendor for a purchase order.

        First, the existing database is checked for an exact match using:

        - ProductName
        - VendorNumber

        If a match exists, the result is returned immediately:

            {
                "Response": "Vendor Matched",
                "VendorId": <database id>,
            }

        If no match exists, a popup displays all vendors associated with
        the product. The popup returns either:

            {
                "Response": "Vendor Selected",
                "VendorId": <database id>,
            }

        or:

            {
                "Response": "New Vendor",
            }
        """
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

        return self.view.show_matching_po_vendors(
            product_name,
            po_vendor,
            records,
        )
