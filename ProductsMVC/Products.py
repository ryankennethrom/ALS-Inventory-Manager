from .ProductsModel import ProductsModel


class Products:
    """
    Controller for product operations.

    This controller reads the existing Products table.
    It does not create or modify the Products schema.
    """

    def __init__(self):
        self.model = ProductsModel()

    def get_product_item_description(self, product_name):
        """
        Return the item description for a product.

        Returns:
            str | None:
                The item description, or None if no matching product
                exists.
        """
        return self.model.get_product_item_description(
            product_name
        )

    def get_product_name_by_item_description(
        self,
        item_description,
    ):
        """
        Return the product name whose ItemDescription matches the
        supplied description.

        Matching is case-insensitive and ignores surrounding whitespace.

        Returns:
            str | None:
                The product name, or None when no match exists.
        """
        return self.model.get_product_name_by_item_description(
            item_description
        )

    def get_product_by_item_description(
        self,
        item_description,
    ):
        """
        Return the complete product row whose ItemDescription matches
        the supplied description.

        Returns:
            dict | None:
                The product row, or None when no match exists.
        """
        return self.model.get_product_by_item_description(
            item_description
        )

    def get_all_products(self):
        """
        Return all products for use by product-selection controls.

        Returns:
            list[dict]:
                Product rows ordered by ProductName.
        """
        return self.model.get_all_products()
    
    def get_product_names(self):
        """
        Return all existing Products.ProductName values.
        """
        return self.model.get_product_names()
