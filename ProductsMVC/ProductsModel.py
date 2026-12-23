from . import ProductsDB


class ProductsModel:
    """
    Data layer for products.

    Reads the existing Products table only. It does not create or modify
    the database schema.
    """

    def get_product_item_description(self, product_name):
        """
        Return the item description for a product.
        """
        return ProductsDB.get_product_item_description(
            product_name
        )

    def get_product_name_by_item_description(
        self,
        item_description,
    ):
        """
        Return the product name matching an item description.
        """
        return ProductsDB.get_product_name_by_item_description(
            item_description
        )

    def get_product_by_item_description(
        self,
        item_description,
    ):
        """
        Return the complete product row matching an item description.
        """
        return ProductsDB.get_product_by_item_description(
            item_description
        )

    def get_all_products(self):
        """
        Return all products.
        """
        return ProductsDB.get_all_products()

    def get_product_names(self):
        """
        Return every product name in the Products table.

        Returns:
            list[str]:
                Product names sorted case-insensitively. Returns an
                empty list when the table is empty or the read fails.
        """
        try:
            return ProductsDB.get_product_names()

        except Exception as error:
            print(
                f"Failed to read product names: {error}"
            )
            return []

    def create_product(
    self,
    product_name,
    unit_of_measure,
    item_description,
    station,
    is_consumable,
    low_supply_count,
    emergency_count,
    is_discontinued,
    conn
):
        """
        Create a Product from a pending purchase-order row.
        """
        return ProductsDB.create_product(
            product_name=product_name,
            unit_of_measure=unit_of_measure,
            item_description=item_description,
            station=station,
            is_consumable=is_consumable,
            low_supply_count=low_supply_count,
            emergency_count=emergency_count,
            is_discontinued=is_discontinued,
            conn=conn
        )
