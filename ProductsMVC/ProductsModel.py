from . import ProductsDB


class ProductsModel:
    """
    Data layer for products.

    Reads the existing Products table only. It does not create or modify
    the database schema.
    """

    def get_product_item_description(self, product_name):
        """Return the item description for a product."""
        return ProductsDB.get_product_item_description(product_name)