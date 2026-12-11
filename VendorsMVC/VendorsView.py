import tkinter as tk
from tkinter import ttk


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

        The window cannot be closed using the title-bar X button.
        """
        parent = self.parent.winfo_toplevel()

        popup = tk.Toplevel(parent)
        popup.title("Vendor Recommendations")
        popup.transient(parent)

        self._center_popup(popup, 900, 520)

        # Prevent the title-bar X button from closing the popup.
        popup.protocol(
            "WM_DELETE_WINDOW",
            lambda: None,
        )

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)

        response = {
            "Response": "New Vendor",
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

        table_frame = ttk.Frame(popup)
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

        tree.bind(
            "<Double-1>",
            select_vendor,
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

        # Ensure keyboard focus starts on the vendor list when possible.
        tree.focus_set()

        # Make the popup modal.
        popup.grab_set()

        popup.wait_window()

        return response