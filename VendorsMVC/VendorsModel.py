from . import VendorsDB


class VendorsModel:
    """
    Data layer for vendor recommendations.

    Reads the existing ProductVendorDetails table only.
    It does not create or modify the database schema.
    """

    def get_matching_vendor(self, product_name, vendor_number):
        """
        Return the first exact product/vendor match.

        Returns:
            dict | None:
        """
        return VendorsDB.get_matching_vendor(
            product_name,
            vendor_number,
        )

    def get_vendors_for_product(self, product_name):
        """
        Return all vendors associated with a product.

        Returns:
            list[dict]:
        """
        return VendorsDB.get_vendors_for_product(product_name)