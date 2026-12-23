from . import VendorsDB


class VendorsModel:
    """
    Data layer for vendor recommendations.
    """

    def get_matching_vendor(
        self,
        product_name,
        vendor_number,
    ):
        return VendorsDB.get_matching_vendor(
            product_name,
            vendor_number,
        )

    def get_vendors_for_product(
        self,
        product_name,
    ):
        return VendorsDB.get_vendors_for_product(
            product_name,
        )

    def get_vendor_detail_id(
        self,
        supplier_name,
        product_name,
        conn=None,
    ):
        """
        Return ProductVendorDetails.id for an exact supplier/product
        match.
        """
        return VendorsDB.get_vendor_detail_id(
            supplier_name=supplier_name,
            product_name=product_name,
            conn=conn,
        )

    def create_vendor_detail(
    self,
    product_name,
    price,
    als_item_number,
    vendor_number,
    vendor_item_number,
    conn=None,
):
        """
        Create a ProductVendorDetails row and return its ID.
        """
        return VendorsDB.create_vendor_detail(
            product_name=product_name,
            price=price,
            als_item_number=als_item_number,
            vendor_number=vendor_number,
            vendor_item_number=vendor_item_number,
            conn=conn,
        )

    def get_vendor_detail_by_id(
        self,
        vendor_id,
        conn=None,
    ):
        """
        Return one ProductVendorDetails row by ID.
        """
        return VendorsDB.get_vendor_detail_by_id(
            vendor_id=vendor_id,
            conn=conn,
        )


    def update_vendor_detail(
        self,
        vendor_id,
        product_name,
        price,
        als_item_number,
        vendor_number,
        vendor_item_number,
        conn=None,
    ):
        """
        Update an existing ProductVendorDetails row.
        """
        return VendorsDB.update_vendor_detail(
            vendor_id=vendor_id,
            product_name=product_name,
            price=price,
            als_item_number=als_item_number,
            vendor_number=vendor_number,
            vendor_item_number=vendor_item_number,
            conn=conn,
        )

    def get_vendor_detail_by_id(
        self,
        vendor_id,
        conn=None,
    ):
        """
        Return one ProductVendorDetails row by ID.
        """
        return VendorsDB.get_vendor_detail_by_id(
            vendor_id=vendor_id,
            conn=conn,
        )


    def update_vendor_detail(
        self,
        vendor_id,
        product_name,
        price,
        als_item_number,
        vendor_number,
        vendor_item_number,
        conn=None,
    ):
        """
        Update one ProductVendorDetails row.
        """
        return VendorsDB.update_vendor_detail(
            vendor_id=vendor_id,
            product_name=product_name,
            price=price,
            als_item_number=als_item_number,
            vendor_number=vendor_number,
            vendor_item_number=vendor_item_number,
            conn=conn,
        )
