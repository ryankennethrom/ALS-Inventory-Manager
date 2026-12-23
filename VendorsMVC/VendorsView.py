import tkinter as tk
from tkinter import messagebox, ttk

class VendorsView:
    """
    View layer for vendor recommendations.

    Owns all Tkinter widgets and popup behavior.
    """

    def __init__(self, parent):
        """
        Args:
            parent:
                The main Tkinter root or application window.
        """
        self.parent = parent

    def _center_popup(self, popup, width, height):
        """
        Center a popup window on the screen.
        """
        popup.update_idletasks()

        screen_width = popup.winfo_screenwidth()
        screen_height = popup.winfo_screenheight()

        x = max((screen_width - width) // 2, 0)
        y = max((screen_height - height) // 2, 0)

        popup.geometry(f"{width}x{height}+{x}+{y}")

    def _build_vendor_table(self, parent, records):
        """
        Build the vendor Treeview and its scrollbar.

        Returns:
            ttk.Treeview: The populated vendor table.
        """
        table_frame = ttk.Frame(parent)
        table_frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=15,
            pady=(0, 10),
        )

        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        columns = (
            "id",
            "ProductName",
            "AlsItemNumber",
            "VendorNumber",
            "VendorItemNumber",
        )

        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        headings = {
            "id": "ID",
            "ProductName": "Product Name",
            "AlsItemNumber": "ALS Item Number",
            "VendorNumber": "Vendor Number",
            "VendorItemNumber": "Vendor Item Number",
        }

        for column in columns:
            tree.heading(
                column,
                text=headings[column],
            )

            tree.column(
                column,
                width=140,
                anchor="w",
            )

        tree.column(
            "id",
            width=70,
            anchor="center",
        )

        tree.column(
            "ProductName",
            width=190,
        )

        tree.column(
            "AlsItemNumber",
            width=150,
        )

        tree.column(
            "VendorItemNumber",
            width=180,
        )

        scrollbar = ttk.Scrollbar(
            table_frame,
            orient="vertical",
            command=tree.yview,
        )

        tree.configure(
            yscrollcommand=scrollbar.set,
        )

        tree.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        for record in records:
            tree.insert(
                "",
                "end",
                iid=str(record["id"]),
                values=(
                    record.get("id", ""),
                    record.get("ProductName", ""),
                    record.get("AlsItemNumber", ""),
                    record.get("VendorNumber", ""),
                    record.get("VendorItemNumber", ""),
                ),
            )

        return tree

    def show_vendor_recommendations(
        self,
        product_name,
        vendor_number,
        records,
    ):
        """
        Show all vendors for a product and return the user's selection.

        The user can:

        - Double-click an existing vendor:
          {"Response": "Vendor Selected", "VendorId": <id>}

        - Select the new-vendor button:
          {"Response": "New Vendor"}

        - Close the window with the title-bar X button:
          {"Response": "Cancelled"}
        """
        parent = self.parent.winfo_toplevel()

        popup = tk.Toplevel(parent)
        popup.title("Vendor Recommendations")
        popup.transient(parent)

        self._center_popup(popup, 900, 520)

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)

        response = {
            "Response": "Cancelled",
        }

        heading_text = (
            "No matching vendor was found for this product and "
            "vendor number.\n\n"
            f"Product: {product_name}\n"
            f"Requested vendor number: {vendor_number}\n\n"
            "Double-click an existing vendor below if it is correct, "
            "or select the button to create a new vendor for this "
            "product."
        )

        ttk.Label(
            popup,
            text=heading_text,
            justify="left",
            wraplength=850,
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=15,
            pady=(15, 10),
        )

        tree = self._build_vendor_table(popup, records)

        def select_vendor(event=None):
            """
            Return the selected vendor after a double-click.
            """
            selection = tree.selection()

            if not selection:
                return

            response.clear()
            response.update(
                {
                    "Response": "Vendor Selected",
                    "VendorId": int(selection[0]),
                }
            )

            popup.destroy()

        def new_vendor():
            """
            Return the new-vendor response.
            """
            response.clear()
            response.update(
                {
                    "Response": "New Vendor",
                }
            )

            popup.destroy()

        def cancel():
            """
            Return the cancelled response.
            """
            response.clear()
            response.update(
                {
                    "Response": "Cancelled",
                }
            )

            popup.destroy()

        tree.bind(
            "<Double-1>",
            select_vendor,
        )

        popup.protocol(
            "WM_DELETE_WINDOW",
            cancel,
        )

        button_frame = ttk.Frame(popup)
        button_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=15,
            pady=(0, 15),
        )

        button_frame.columnconfigure(
            0,
            weight=1,
        )

        ttk.Button(
            button_frame,
            text="This is a new vendor for this product",
            command=new_vendor,
        ).grid(
            row=0,
            column=1,
            sticky="e",
        )

        tree.focus_set()

        popup.grab_set()
        popup.wait_window()

        return response

    def show_matching_po_vendors(
        self,
        product_name,
        po_vendor,
        records,
    ):
        """
        Show existing vendors for a product when the purchase-order
        vendor is not recognized.

        The user can:

        - Double-click an existing vendor:
          {"Response": "Vendor Selected", "VendorId": <id>}

        - Select the new-vendor button:
          {"Response": "New Vendor"}

        - Close the window with the title-bar X button:
          {"Response": "Cancelled"}
        """
        parent = self.parent.winfo_toplevel()

        popup = tk.Toplevel(parent)
        popup.title("Vendor Recommendations")
        popup.transient(parent)

        self._center_popup(popup, 900, 520)

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)

        response = {
            "Response": "Cancelled",
        }

        heading_text = (
            f"You are about to import a pending order for the product '{product_name}'. "
            f"The import file shows a vendor for '{product_name}' that the system doesn't recognize '{po_vendor}'.\n\n"
            f"If the vendor '{po_vendor}' exists below under a different alias, double-click it. If the vendor '{po_vendor}' is a new vendor for the product '{product_name}', "
            f"select the button on the bottom right"
        )

        ttk.Label(
            popup,
            text=heading_text,
            justify="left",
            wraplength=850,
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=15,
            pady=(15, 10),
        )

        tree = self._build_vendor_table(popup, records)

        def select_vendor(event=None):
            """
            Return the selected vendor after a double-click.
            """
            selection = tree.selection()

            if not selection:
                return

            response.clear()
            response.update(
                {
                    "Response": "Vendor Selected",
                    "VendorId": int(selection[0]),
                }
            )

            popup.destroy()

        def new_vendor():
            """
            Return the new-vendor response.
            """
            response.clear()
            response.update(
                {
                    "Response": "New Vendor",
                }
            )

            popup.destroy()

        def cancel():
            """
            Return the cancelled response.
            """
            response.clear()
            response.update(
                {
                    "Response": "Cancelled",
                }
            )

            popup.destroy()

        tree.bind(
            "<Double-1>",
            select_vendor,
        )

        popup.protocol(
            "WM_DELETE_WINDOW",
            cancel,
        )

        button_frame = ttk.Frame(popup)
        button_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=15,
            pady=(0, 15),
        )

        button_frame.columnconfigure(
            0,
            weight=1,
        )

        ttk.Button(
            button_frame,
            text=(
                f"'{po_vendor}' is a new vendor for "
                f"'{product_name}'"
            ),
            command=new_vendor,
        ).grid(
            row=0,
            column=1,
            sticky="e",
        )

        tree.focus_set()

        popup.grab_set()
        popup.wait_window()

        return response

    def ask_update_vendor_details(
    self,
    changes,
    pending_row=None,
    parent=None,
):
        """
        Let the user choose which values should be used to update an
        existing ProductVendorDetails row.

        Args:
            changes:
                List of dictionaries with:
                    {
                        "field": str,
                        "old_value": object,
                        "new_value": object,
                    }

            pending_row (dict | None):
                The purchase-order row, used for the description.

            parent:
                Optional Tkinter parent.

        Returns:
            dict | None:
                Selected values, or None when the user cancels.
        """
        if not changes:
            return {}

        if parent is None:
            parent = self.parent

        if pending_row is None:
            pending_row = {}

        popup = tk.Toplevel(parent)
        popup.title("Update Product Vendor Details?")
        popup.transient(parent)
        popup.grab_set()

        self._center_popup(
            popup,
            760,
            max(300, 180 + len(changes) * 90),
        )

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)

        result = {"values": None}

        ttk.Label(
            popup,
            text=(
                f"You are about to import a pending order for the product "
                f"'{pending_row.get('ProductName')}'. The pending order "
                "indicates that vendor details for this product has changed. "
                "Please check the vendor detail changes below.\n"
                "Choose which value to keep for each field and click apply."
            ),
            justify="left",
            wraplength=700,
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=20,
            pady=(20, 10),
        )

        changes_frame = ttk.Frame(popup)
        changes_frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=20,
            pady=(0, 10),
        )
        changes_frame.columnconfigure(1, weight=1)

        selected_values = {}
        value_labels = {}

        for row_index, change in enumerate(changes):
            field = change["field"]
            old_value = change.get("old_value")
            new_value = change.get("new_value")

            old_text = "" if old_value is None else str(old_value)
            new_text = "" if new_value is None else str(new_value)

            # Default to the new value.
            selected_values[field] = new_value

            ttk.Label(
                changes_frame,
                text=f"{field}:",
                font=("TkDefaultFont", 9, "bold"),
            ).grid(
                row=row_index,
                column=0,
                sticky="nw",
                padx=(0, 10),
                pady=8,
            )

            value_label = ttk.Label(
                changes_frame,
                text=f"{old_text} -> {new_text}",
                wraplength=320,
                justify="left",
            )
            value_label.grid(
                row=row_index,
                column=1,
                sticky="w",
                padx=(0, 10),
                pady=8,
            )
            value_labels[field] = value_label

            button_frame = ttk.Frame(changes_frame)
            button_frame.grid(
                row=row_index,
                column=2,
                sticky="e",
                pady=4,
            )

            def choose_old_value(
                field_name=field,
                chosen_value=old_value,
                old_display=old_text,
            ):
                selected_values[field_name] = chosen_value
                value_labels[field_name].configure(
                    text=f"{old_display} -> {old_display}",
                )

            def choose_new_value(
                field_name=field,
                chosen_value=new_value,
                old_display=old_text,
                new_display=new_text,
            ):
                selected_values[field_name] = chosen_value
                value_labels[field_name].configure(
                    text=f"{old_display} -> {new_display}",
                )

            ttk.Button(
                button_frame,
                text="Keep old value",
                command=choose_old_value,
            ).pack(
                side="left",
                padx=(0, 5),
            )

            ttk.Button(
                button_frame,
                text="Use new value",
                command=choose_new_value,
            ).pack(
                side="left",
            )

        button_frame = ttk.Frame(popup)
        button_frame.grid(
            row=2,
            column=0,
            sticky="e",
            padx=20,
            pady=(0, 20),
        )

        def cancel():
            result["values"] = None
            popup.destroy()

        def apply():
            result["values"] = dict(selected_values)
            popup.destroy()

        ttk.Button(
            button_frame,
            text="Cancel",
            command=cancel,
        ).pack(
            side="right",
            padx=(8, 0),
        )

        ttk.Button(
            button_frame,
            text="Apply",
            command=apply,
        ).pack(
            side="right",
        )

        popup.protocol("WM_DELETE_WINDOW", cancel)
        popup.wait_window()

        return result["values"]

