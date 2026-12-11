from .ProductsModel import ProductsModel


class Products:
    """
    Controller for products.

    This controller does not create a tab or modify the Products schema.
    """

    def __init__(self):
        self.model = ProductsModel()

    def get_product_item_description(self, product_name):
        """
        Return the item description for the specified product.

        Returns:
            str | None: The description, or None if no matching product
            exists.
        """
        return self.model.get_product_item_description(product_name)