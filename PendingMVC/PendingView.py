import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from relation_widget_builder import RelationWidgetBuilder
from VendorsMVC.Vendors import Vendors
from entry_helpers import attach_helper
import DB

SKIP_ORDER = "__skip_order__"

class PendingView:
    """
    View layer for purchase orders.

    Owns all Tkinter widgets. It never calls the database directly.
    """
    def __init__(self, controller):
        self.controller = controller
        self.tab = None
        self.inner_notebook = None
        self.relation_widgets = []
    
    # ------------------------------------------------------------------
    # Purchase Orders tab
    # ------------------------------------------------------------------
    def create_pending_tab(self, notebook):
        """
        Create the Purchase Orders tab with four subtabs:

            Awaiting
            Received Completely
            All
            Raw Pending Table
        """
        if self.tab is not None and self.tab.winfo_exists():
            if self.tab.master is notebook:
                return self.tab

            raise ValueError(
                "A Purchase Orders tab already exists in another "
                "notebook."
            )

        self.tab = ttk.Frame(notebook)

        notebook.add(
            self.tab,
            text="Purchase Orders",
        )

        self.tab.columnconfigure(0, weight=1)
        self.tab.rowconfigure(1, weight=1)

        # --------------------------------------------------------------
        # Main-tab action bar
        # --------------------------------------------------------------

        action_frame = ttk.Frame(self.tab)

        action_frame.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=10,
            pady=(10, 0),
        )

        action_frame.columnconfigure(0, weight=1)

        ttk.Button(
            action_frame,
            text="Import Orders",
            command=self.choose_and_import_orders,
        ).grid(
            row=0,
            column=1,
            sticky="e",
        )

        # --------------------------------------------------------------
        # Purchase-order subtabs
        # --------------------------------------------------------------

        self.inner_notebook = ttk.Notebook(self.tab)

        self.inner_notebook.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=10,
            pady=10,
        )

        self.relation_widgets = []

        self._build_relation_subtab(
            self.inner_notebook,
            "Awaiting",
            "PendingAwaiting",
        )

        self._build_relation_subtab(
            self.inner_notebook,
            "Received Completely",
            "PendingReceivedCompletely",
        )

        self._build_relation_subtab(
            self.inner_notebook,
            "All",
            "PendingReceipts",
        )

        self._build_relation_subtab(
            self.inner_notebook,
            "Raw Pending Table",
            "Pending",
        )

        return self.tab

        
    def _build_relation_subtab(
        self,
        notebook,
        title,
        relation_name,
    ):
        """
        Add one subtab containing only the RelationWidget.
        """
        frame = ttk.Frame(notebook)
        notebook.add(frame, text=title)

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        widget = (
            RelationWidgetBuilder()
            .default_search_text("")
            .simple_search_field("PONum")
            .relation_name(relation_name)
            .labels(["Admin"])
            .parent(frame)
            .order_by("Id DESC")
            .is_view(relation_name != "Pending")
            .build()
        )

        widget.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        self.relation_widgets.append(widget)

        return frame

    def _build_pending_subtab(
    self,
    title,
    relation_name,
    is_view,
):
        """
        Create one pending-order subtab and grid its relation widget.
        """
        frame = ttk.Frame(self.inner_notebook)

        self.inner_notebook.add(
            frame,
            text=title,
        )

        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        widget = (
            RelationWidgetBuilder()
            .default_search_text("")
            .simple_search_field("PONum")
            .relation_name(relation_name)
            .labels(["Admin"])
            .parent(frame)
            .order_by("Id DESC")
            .is_view(is_view)
            .build()
        )

        widget.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        self.relation_widgets.append(widget)

        return widget

    def refresh_pending_tab(self):
        """
        Reload every purchase-order relation widget.
        """
        for widget in self.relation_widgets:
            widget.refresh()

    # ------------------------------------------------------------------
    # Import actions
    # ------------------------------------------------------------------

    def choose_and_import_orders(self):
        """
        Select a CSV or Excel file and import its purchase orders.
        """
        file_path = filedialog.askopenfilename(
            parent=self.tab,
            title="Import Purchase Orders",
            filetypes=[
                (
                    "CSV and Excel files",
                    "*.csv *.xlsx *.xlsm *.xls",
                ),
                (
                    "CSV files",
                    "*.csv",
                ),
                (
                    "Excel files",
                    "*.xlsx *.xlsm *.xls",
                ),
                (
                    "All files",
                    "*.*",
                ),
            ],
        )

        if not file_path:
            return

        try:
            result = self.controller.import_pending(
                file_path
            )

        except Exception as exc:
            messagebox.showerror(
                "Import Failed",
                str(exc),
                parent=self.tab,
            )
            return

        if result is None:
            messagebox.showerror(
                "Import Failed",
                "The purchase-order import could not be "
                "completed.",
                parent=self.tab,
            )
            return

        messagebox.showinfo(
            "Import Complete",
            (
                "Purchase orders were imported successfully.\n\n"
                f"Import ID: {result}"
            ),
            parent=self.tab,
        )

    # ------------------------------------------------------------------
    # Naming dialog for unnamed purchase orders
    # ------------------------------------------------------------------

    def prompt_pending_names(self, unnamed_rows):
        """
        Ask the user to name purchase orders that could not be matched
        to a product automatically.

        Args:
            unnamed_rows (list[dict]):
                Pending rows, each containing at least "Id",
                "PONum", "Line", "SupplierName" and "ItemDescrip".

        Returns:
            list[tuple[int, str]] | None:
                A list of (pending_id, product_name) pairs, or None
                when the user cancels the naming step.
        """
        if not unnamed_rows:
            return []

        if self.tab is None or not self.tab.winfo_exists():
            raise RuntimeError(
                "Create the Purchase Orders tab before naming "
                "purchase orders."
            )

        product_names = self._product_choices()

        if not product_names:
            messagebox.showwarning(
                "No Products Available",
                (
                    "No products are available to name these "
                    "purchase orders. Add products first, then "
                    "import again."
                ),
                parent=self.tab,
            )
            return None

        return self._build_naming_popup(
            unnamed_rows,
            product_names,
        )

    def _product_choices(self):
        """
        Return the sorted list of product names for the naming dialog.
        """
        try:
            products = self.controller.products.get_all_products()

        except Exception as error:
            print(
                f"Failed to read products for naming: {error}"
            )
            return []

        names = []

        for product in products or []:
            name = product.get("ProductName")

            if name:
                names.append(name)

        return sorted(set(names))

    def _build_naming_popup(self, unnamed_rows, product_names):
        """
        Build and display the naming popup.

        Each unnamed row is shown with a combobox of product names.
        The user may also skip a row, leaving it unnamed.
        """
        parent = self.tab.winfo_toplevel()

        popup = tk.Toplevel(parent)
        popup.title("Name Purchase Orders")
        popup.transient(parent)

        self._center_popup(
            popup,
            900,
            560,
        )

        popup.grab_set()

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)

        state = {
            "result": None,
        }

        # --------------------------------------------------------------
        # Heading
        # --------------------------------------------------------------

        ttk.Label(
            popup,
            text=(
                "The following purchase orders could not be matched "
                "to a product automatically.\n"
                "Assign a product to each one, or leave it unnamed."
            ),
            justify="left",
            wraplength=850,
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=20,
            pady=(20, 10),
        )

        # --------------------------------------------------------------
        # Scrollable assignment area
        # --------------------------------------------------------------

        container = ttk.Frame(popup)
        container.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=20,
        )

        container.columnconfigure(0, weight=1)
        container.rowconfigure(0, weight=1)

        canvas = tk.Canvas(
            container,
            highlightthickness=0,
        )

        canvas.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        scrollbar = ttk.Scrollbar(
            container,
            orient="vertical",
            command=canvas.yview,
        )

        scrollbar.grid(
            row=0,
            column=1,
            sticky="ns",
        )

        canvas.configure(
            yscrollcommand=scrollbar.set
        )

        rows_frame = ttk.Frame(canvas)

        canvas.create_window(
            (0, 0),
            window=rows_frame,
            anchor="nw",
        )

        rows_frame.bind(
            "<Configure>",
            lambda event: canvas.configure(
                scrollregion=canvas.bbox("all")
            ),
        )

        rows_frame.columnconfigure(
            3,
            weight=1,
        )

        # Header row
        headers = (
            "PO Number",
            "Line",
            "Supplier",
            "Item Description",
            "Product",
        )

        for column, text in enumerate(headers):
            ttk.Label(
                rows_frame,
                text=text,
                font=(
                    "TkDefaultFont",
                    9,
                    "bold",
                ),
            ).grid(
                row=0,
                column=column,
                sticky="w",
                padx=6,
                pady=(0, 6),
            )

        selections = {}

        for index, record in enumerate(unnamed_rows):
            grid_row = index + 1

            ttk.Label(
                rows_frame,
                text=str(record.get("PONum", "") or ""),
            ).grid(
                row=grid_row,
                column=0,
                sticky="w",
                padx=6,
                pady=3,
            )

            ttk.Label(
                rows_frame,
                text=str(record.get("Line", "") or ""),
            ).grid(
                row=grid_row,
                column=1,
                sticky="w",
                padx=6,
                pady=3,
            )

            ttk.Label(
                rows_frame,
                text=str(
                    record.get("SupplierName", "") or ""
                ),
                wraplength=160,
                justify="left",
            ).grid(
                row=grid_row,
                column=2,
                sticky="w",
                padx=6,
                pady=3,
            )

            ttk.Label(
                rows_frame,
                text=str(
                    record.get("ItemDescrip", "") or ""
                ),
                wraplength=260,
                justify="left",
            ).grid(
                row=grid_row,
                column=3,
                sticky="w",
                padx=6,
                pady=3,
            )

            choice = tk.StringVar(value="")

            combo = ttk.Combobox(
                rows_frame,
                textvariable=choice,
                values=product_names,
                state="readonly",
                width=28,
            )

            combo.grid(
                row=grid_row,
                column=4,
                sticky="w",
                padx=6,
                pady=3,
            )

            selections[record["Id"]] = choice

        # --------------------------------------------------------------
        # Action buttons
        # --------------------------------------------------------------

        button_frame = ttk.Frame(popup)

        button_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=20,
            pady=(10, 20),
        )

        button_frame.columnconfigure(
            0,
            weight=1,
        )

        def confirm():
            """
            Collect the assignments and close the popup.
            """
            assignments = []

            for pending_id, choice in selections.items():
                product_name = choice.get().strip()

                if product_name:
                    assignments.append(
                        (pending_id, product_name)
                    )

            state["result"] = assignments
            popup.destroy()

        def cancel():
            """
            Abort the naming step.
            """
            state["result"] = None
            popup.destroy()

        ttk.Button(
            button_frame,
            text="Cancel Import",
            command=cancel,
        ).grid(
            row=0,
            column=1,
            padx=(0, 10),
        )

        ttk.Button(
            button_frame,
            text="Save Names",
            command=confirm,
        ).grid(
            row=0,
            column=2,
        )

        popup.protocol(
            "WM_DELETE_WINDOW",
            cancel,
        )

        popup.wait_window()

        return state["result"]

    # ------------------------------------------------------------------
    # Popup helpers
    # ------------------------------------------------------------------

    def _center_popup(self, popup, width, height):
        """
        Center a Toplevel window on the screen.

        The window is sized to width x height and positioned so its
        center matches the screen center.
        """
        popup.update_idletasks()

        screen_width = popup.winfo_screenwidth()
        screen_height = popup.winfo_screenheight()

        x = max(
            (screen_width - width) // 2,
            0,
        )

        y = max(
            (screen_height - height) // 2,
            0,
        )

        popup.geometry(
            f"{width}x{height}+{x}+{y}"
        )

    # ------------------------------------------------------------------
    # PO recommendation popup for exact matches
    # ------------------------------------------------------------------

    def show_matching_po_popup(
        self,
        product_name,
        item_description,
        records,
    ):
        """
        Show matching purchase orders one at a time.

        The user can:

        - Select a purchase order.
        - Mark the current purchase order as outdated.
        - Log the transaction with an external PONumber.

        All outcomes return the same dictionary format used by
        show_po_recommendations_popup().
        """
        if self.tab is None or not self.tab.winfo_exists():
            raise RuntimeError(
                "Create the Purchase Orders tab before requesting "
                "a PO recommendation."
            )

        if not records:
            return {
                "Response": "Log with No PO reference",
            }

        parent = self.tab.winfo_toplevel()

        popup = tk.Toplevel(parent)
        popup.title("Purchase Order Match")
        popup.transient(parent)

        # Remove the title bar, including the X button.
        # popup.overrideredirect(True)

        self._center_popup(
            popup,
            900,
            560,
        )

        popup.grab_set()

        popup.columnconfigure(0, weight=1)
        popup.columnconfigure(1, weight=0)
        popup.rowconfigure(1, weight=1)

        state = {
            "index": 0,
            "result": {
                "Response": "Cancelled",
            },
        }

        # --------------------------------------------------------------
        # Heading
        # --------------------------------------------------------------
        heading_lines = [
            "We are expecting an order for this product.",
            "",
            f"Product: {product_name}",
        ]

        if item_description:
            heading_lines.append(
                f"Expected description: {item_description}"
            )

        ttk.Label(
            popup,
            text="\n".join(heading_lines),
            justify="left",
            wraplength=850,
        ).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=20,
            pady=(20, 10),
        )
        
        # --------------------------------------------------------------
        # Details area
        # --------------------------------------------------------------

        details_frame = ttk.LabelFrame(
            popup,
            text="Purchase Order Details",
        )

        details_frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=(20, 10),
            pady=(0, 10),
        )

        details_frame.columnconfigure(
            1,
            weight=1,
        )

        detail_fields = (
            ("PONum", "PO Number"),
            ("Line", "Line"),
            ("PODate", "PO Date"),
            ("SupplierName", "Supplier"),
            ("ItemDescrip", "Item Description"),
            ("OrdQty", "Ordered Qty"),
            ("UnitPrice", "Unit Price"),
            ("Curr", "Currency"),
            ("UOM", "UOM"),
            ("Requestor", "Requestor"),
            ("ReqNum", "Requisition"),
            ("Buyer", "Buyer"),
            ("Location", "Location"),
            ("Dept", "Department"),
        )

        value_labels = {}

        for row_index, (key, label_text) in enumerate(
            detail_fields
        ):
            ttk.Label(
                details_frame,
                text=f"{label_text}:",
                font=(
                    "TkDefaultFont",
                    9,
                    "bold",
                ),
            ).grid(
                row=row_index,
                column=0,
                sticky="nw",
                padx=(10, 8),
                pady=3,
            )

            value_label = ttk.Label(
                details_frame,
                text="",
                wraplength=520,
                justify="left",
            )

            value_label.grid(
                row=row_index,
                column=1,
                sticky="nw",
                padx=(0, 10),
                pady=3,
            )

            value_labels[key] = value_label

        # --------------------------------------------------------------
        # Navigation panel
        # --------------------------------------------------------------

        nav_frame = ttk.LabelFrame(
            popup,
            text="Matches",
        )

        nav_frame.grid(
            row=1,
            column=1,
            sticky="ns",
            padx=(10, 20),
            pady=(0, 10),
        )

        position_label = ttk.Label(
            nav_frame,
            text="",
            anchor="center",
        )

        position_label.grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=10,
            pady=(10, 6),
        )

        match_list = tk.Listbox(
            nav_frame,
            height=12,
            width=28,
            exportselection=False,
        )

        match_list.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=10,
        )

        nav_frame.rowconfigure(
            1,
            weight=1,
        )

        nav_scrollbar = ttk.Scrollbar(
            nav_frame,
            orient="vertical",
            command=match_list.yview,
        )

        match_list.configure(
            yscrollcommand=nav_scrollbar.set
        )

        nav_scrollbar.grid(
            row=1,
            column=1,
            sticky="ns",
        )

        for record in records:
            match_list.insert(
                "end",
                (
                    f"PO {record.get('PONum', '')} "
                    f"(Line {record.get('Line', '')})"
                ),
            )

        # --------------------------------------------------------------
        # Action buttons
        # --------------------------------------------------------------

        button_frame = ttk.Frame(popup)

        button_frame.grid(
            row=2,
            column=0,
            columnspan=2,
            sticky="ew",
            padx=20,
            pady=(0, 20),
        )

        button_frame.columnconfigure(
            0,
            weight=1,
        )

        def show_current():
            """
            Display the currently selected matching PO.
            """
            record = records[state["index"]]

            for key, label in value_labels.items():
                label.configure(
                    text=str(
                        record.get(key, "")
                        or ""
                    )
                )

            position_label.configure(
                text=(
                    f"Match {state['index'] + 1} "
                    f"of {len(records)}"
                )
            )

            match_list.selection_clear(
                0,
                "end",
            )

            match_list.selection_set(
                state["index"]
            )

            match_list.see(
                state["index"]
            )

        def select_match(event=None):
            """
            Display the match selected in the list.
            """
            selection = match_list.curselection()

            if selection:
                state["index"] = selection[0]
                show_current()

        def mark_outdated():
            """
            Advance to the next matching PO.
            """
            if state["index"] + 1 < len(records):
                state["index"] += 1
                show_current()
                return

            messagebox.showinfo(
                "No More Matches",
                (
                    "There are no further matching purchase "
                    "orders."
                ),
                parent=popup,
            )

        def confirm_match():
            """
            Return the selected PO using the standard response shape.
            """
            state["result"] = {
                "Response": "PO selected",
                "PendingId": records[
                    state["index"]
                ]["Id"],
            }

            popup.destroy()

        def log_with_no_po_reference():
            """
            Return the no-PO response.
            """
            state["result"] = {
                "Response": "Log with No PO reference",
            }

            popup.destroy()

        match_list.bind(
            "<<ListboxSelect>>",
            select_match,
        )

        ttk.Button(
            button_frame,
            text="This is the right purchase order",
            command=confirm_match,
        ).grid(
            row=0,
            column=2,
            padx=(0, 10),
        )

        ttk.Button(
            button_frame,
            text="Log with external PONumber",
            command=log_with_no_po_reference,
        ).grid(
            row=0,
            column=3,
        )

        show_current()

        popup.wait_window()

        return state["result"]

        
    # ------------------------------------------------------------------
    # PO recommendation popup for manual selection
    # ------------------------------------------------------------------

    def show_po_recommendations_popup(
        self,
        product_name,
        records,
        item_description=None,
    ):
        """
        Show all waiting purchase orders and return the user's choice.

        Returns:
            dict:
                {
                    "Response": "PO selected",
                    "PendingId": <int>,
                }

                or:

                {
                    "Response": "Log with No PO reference",
                }

                or:

                {
                    "Response": "Cancelled",
                }
        """
        if self.tab is None or not self.tab.winfo_exists():
            raise RuntimeError(
                "Create the Purchase Orders tab before requesting "
                "PO recommendations."
            )

        parent = self.tab.winfo_toplevel()

        popup = tk.Toplevel(parent)
        popup.title("Pending Purchase Orders")
        popup.transient(parent)

        self._center_popup(
            popup,
            900,
            520,
        )

        popup.grab_set()

        response = {
            "Response": "Cancelled",
        }

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)

        message = (
            "System cannot find a pending Purchase Order (PO) "
            "record for this product. Please review the pending "
            "POs below and double-click the matching PO if you "
            "recognize it. If you know what you are logging "
            "doesn't have a pending PO record, then click "
            "'Log with external PONumber' instead."
        )

        if product_name and item_description:
            heading = (
                f"Product: {product_name}\n"
                f"Expected item description: "
                f"{item_description}\n\n"
                f"{message}"
            )
        elif product_name:
            heading = (
                f"Product: {product_name}\n\n"
                f"{message}"
            )
        elif item_description:
            heading = (
                f"Expected item description: "
                f"{item_description}\n\n"
                f"{message}"
            )
        else:
            heading = message

        ttk.Label(
            popup,
            text=heading,
            wraplength=850,
            justify="left",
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
        )

        table_frame.columnconfigure(
            0,
            weight=1,
        )

        table_frame.rowconfigure(
            0,
            weight=1,
        )

        columns = (
            "PONum",
            "Line",
            "SupplierName",
            "ItemDescrip",
            "OrdQty",
        )

        tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse",
        )

        for column in columns:
            tree.heading(
                column,
                text=column,
            )

            tree.column(
                column,
                width=140,
                anchor="w",
            )

        tree.column(
            "ItemDescrip",
            width=270,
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
                iid=str(record["Id"]),
                values=tuple(
                    record.get(column, "")
                    for column in columns
                ),
            )

        def select_po(event=None):
            """
            Return the selected PO.
            """
            selection = tree.selection()

            if not selection:
                return

            response.clear()
            response.update(
                {
                    "Response": "PO selected",
                    "PendingId": int(selection[0]),
                }
            )

            popup.destroy()

        def no_po_reference():
            """
            Return the no-PO response.
            """
            response.clear()
            response.update(
                {
                    "Response": (
                        "Log with No PO reference"
                    ),
                }
            )

            popup.destroy()

        tree.bind(
            "<Double-1>",
            select_po,
        )

        button_frame = ttk.Frame(popup)

        button_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=15,
            pady=15,
        )

        button_frame.columnconfigure(
            0,
            weight=1,
        )

        ttk.Button(
            button_frame,
            text="Log with external PONumber",
            command=no_po_reference,
        ).grid(
            row=0,
            column=1,
        )

        popup.protocol(
            "WM_DELETE_WINDOW",
            popup.destroy,
        )

        popup.wait_window()

        return response

    def ask_for_product_name(
    self,
    pending_row,
    conn,
    product_names=None
):
        """
        Ask the user to select an existing product for one pending row.

        Typing filters the suggestion list to product names that start
        with the entered text (case-insensitive). The suggestion popup
        does not steal focus from the entry.

        Returns:
            str | None:
                - Exact existing product name when the user confirms.
                - SKIP_ORDER when the user clicks "Skip this Order"
                  (caller should ignore this Excel row).
                - None when the user cancels the dialog.
        """
        if not pending_row:
            return None

        if product_names is None:
            product_names = self.controller.get_product_names()

        # Preserve exact database values.
        all_product_names = sorted(
            {
                name
                for name in product_names
                if isinstance(name, str) and name.strip()
            },
            key=str.casefold,
        )

        if not all_product_names:
            raise ValueError(
                "No products are available for naming this purchase order."
            )

        parent = getattr(self, "tab", None)
        if parent is not None and parent.winfo_exists():
            parent = parent.winfo_toplevel()
        else:
            parent = tk._default_root

        if parent is None or not parent.winfo_exists():
            raise RuntimeError(
                "A Tk root window is required before naming purchase orders."
            )

        popup = tk.Toplevel(parent)
        popup.title("Name Purchase Order")
        popup.transient(parent)

        self._center_popup(popup, 700, 600)

        popup.columnconfigure(0, weight=1)
        popup.rowconfigure(1, weight=1)
        
        result = {"product_name": None}

        # --------------------------------------------------------------
        # Heading
        # --------------------------------------------------------------

        ttk.Label(
            popup,
            text=(
                "This purchase order does not match an existing product.\n"
                "Select an existing product name, create a product from "
                "this order, or skip this order."
            ),
            justify="left",
            wraplength=840,
        ).grid(
            row=0,
            column=0,
            sticky="ew",
            padx=20,
            pady=(20, 10),
        )

        # --------------------------------------------------------------
        # Purchase-order details
        # --------------------------------------------------------------

        self._build_pending_order_details(
            popup,
            pending_row,
            row=1,
        )
        
        # --------------------------------------------------------------
        # Existing product entry + autocomplete list
        # --------------------------------------------------------------

        entry_frame = ttk.LabelFrame(popup, text="Existing Product")
        entry_frame.grid(
            row=2,
            column=0,
            sticky="ew",
            padx=20,
            pady=(0, 10),
        )
        entry_frame.columnconfigure(1, weight=1)

        ttk.Label(entry_frame, text="Product name:").grid(
            row=0,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=10,
        )

        product_name_var = tk.StringVar(master=popup)

        product_entry = ttk.Entry(
            entry_frame,
            textvariable=product_name_var,
        )
        product_entry.grid(
            row=0,
            column=1,
            sticky="ew",
            padx=(0, 10),
            pady=10,
        )

        # Suggestion list in a borderless Toplevel, guided by attach_fuzzy_list.
        dropdown = tk.Toplevel(popup)
        dropdown.withdraw()
        dropdown.overrideredirect(True)
        dropdown.transient(popup)

        list_frame = ttk.Frame(dropdown)
        list_frame.pack(fill="both", expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient="vertical")
        scrollbar.pack(side="right", fill="y")

        product_listbox = tk.Listbox(
            list_frame,
            height=8,
            yscrollcommand=scrollbar.set,
            exportselection=False,
        )
        product_listbox.pack(side="left", fill="both", expand=True)

        scrollbar.config(command=product_listbox.yview)

        def position_dropdown():
            if not dropdown.winfo_exists():
                return
            popup.update_idletasks()
            x = product_entry.winfo_rootx()
            y = product_entry.winfo_rooty() + product_entry.winfo_height()
            dropdown.geometry(f"+{x}+{y}")

        def show_dropdown():
            position_dropdown()
            dropdown.deiconify()
            dropdown.lift()

        def hide_dropdown():
            if dropdown.winfo_exists():
                dropdown.withdraw()

        def update_suggestions(*_args):
            """
            Filter suggestions by prefix and show the dropdown.
            """
            text = product_name_var.get().strip()
            prefix = text.casefold()

            product_listbox.delete(0, tk.END)

            if not prefix:
                matches = all_product_names
            else:
                matches = [
                    name
                    for name in all_product_names
                    if name.casefold().startswith(prefix)
                ]

            for name in matches:
                product_listbox.insert(tk.END, name)

            if matches:
                show_dropdown()
            else:
                hide_dropdown()

        def move_selection(event):
            """
            Move selection up/down in the suggestion list.
            """
            size = product_listbox.size()
            if size == 0:
                return "break"

            selection = product_listbox.curselection()
            current = selection[0] if selection else -1

            if event.keysym == "Down":
                next_index = min(current + 1, size - 1)
            else:
                next_index = max(current - 1, 0)

            product_listbox.selection_clear(0, tk.END)
            product_listbox.selection_set(next_index)
            product_listbox.activate(next_index)
            product_listbox.see(next_index)

            return "break"

        def select_from_list(event=None):
            """
            Copy selected suggestion into the entry.
            """
            selection = product_listbox.curselection()
            if not selection:
                return "break"

            chosen = product_listbox.get(selection[0])
            product_name_var.set(chosen)
            hide_dropdown()
            product_entry.focus_set()
            product_entry.icursor(tk.END)
            return "break"

        def is_inside_widget(widget, event):
            if not widget.winfo_exists():
                return False
            x = widget.winfo_rootx()
            y = widget.winfo_rooty()
            return (
                x <= event.x_root <= x + widget.winfo_width()
                and y <= event.y_root <= y + widget.winfo_height()
            )

        def close_dropdown_if_outside(event):
            """
            Close suggestions when clicking outside entry and dropdown.
            """
            if not dropdown.winfo_exists():
                return
            if is_inside_widget(product_entry, event):
                return
            if is_inside_widget(dropdown, event):
                return
            hide_dropdown()

        product_name_var.trace_add("write", update_suggestions)

        product_entry.bind("<Down>", move_selection)
        product_entry.bind("<Up>", move_selection)
        product_entry.bind("<Return>", select_from_list)
        product_entry.bind("<Escape>", lambda e: (hide_dropdown(), "break"))

        product_listbox.bind("<ButtonRelease-1>", select_from_list)

        popup.bind("<Configure>", lambda e: position_dropdown(), add="+")
        popup.bind("<Button-1>", close_dropdown_if_outside, add="+")
        popup.protocol("WM_DELETE_WINDOW", lambda: popup.destroy())

        product_entry.focus_set()
        update_suggestions()
        
        # --------------------------------------------------------------
        # Create-product-from-order section
        # --------------------------------------------------------------

        create_frame = ttk.LabelFrame(
            popup,
            text="Create Product from this Order",
        )
        create_frame.grid(
            row=3,
            column=0,
            sticky="ew",
            padx=20,
            pady=(0, 10),
        )
        create_frame.columnconfigure(1, weight=1)

        ttk.Label(
            create_frame,
            text=(
                "Use this section to create a new product using details "
                "from this purchase order. All fields are required unless "
                "marked otherwise."
            ),
            wraplength=650,
            justify="left",
        ).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
            padx=10,
            pady=(8, 4),
        )

        # ProductName
        ttk.Label(
            create_frame,
            text="Product name:",
        ).grid(
            row=1,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_product_name_var = tk.StringVar(master=popup)
        create_product_name_entry = ttk.Entry(
            create_frame,
            textvariable=create_product_name_var,
        )
        create_product_name_entry.grid(
            row=1,
            column=1,
            sticky="ew",
            padx=(0, 10),
            pady=4,
        )

        # Station
        ttk.Label(
            create_frame,
            text="Station:",
        ).grid(
            row=2,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_station_var = tk.StringVar(master=popup)
        create_station_entry = ttk.Entry(
            create_frame,
            textvariable=create_station_var,
        )
        create_station_entry.grid(
            row=2,
            column=1,
            sticky="ew",
            padx=(0, 10),
            pady=4,
        )

        attach_helper(
            root=popup,
            entry_name="Station",
            entry=create_station_entry,
            db_path=DB.get_db_path(),
            labels=["Admin"],
            all_columns={
                "Station": "Station",
            },
            all_column_types={
                "Station": "text",
            },
        )

        # IsConsumable (y/n)
        ttk.Label(
            create_frame,
            text="Is consumable (y/n):",
        ).grid(
            row=3,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_is_consumable_var = tk.StringVar(master=popup, value="y")
        create_is_consumable_entry = ttk.Entry(
            create_frame,
            textvariable=create_is_consumable_var,
            width=5,
        )
        create_is_consumable_entry.grid(
            row=3,
            column=1,
            sticky="w",
            padx=(0, 10),
            pady=4,
        )

        # LowSupplyCount
        ttk.Label(
            create_frame,
            text="Low supply count:",
        ).grid(
            row=4,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_low_supply_var = tk.StringVar(master=popup, value="0")
        create_low_supply_entry = ttk.Entry(
            create_frame,
            textvariable=create_low_supply_var,
            width=10,
        )
        create_low_supply_entry.grid(
            row=4,
            column=1,
            sticky="w",
            padx=(0, 10),
            pady=4,
        )

        # EmergencyCount
        ttk.Label(
            create_frame,
            text="Emergency count:",
        ).grid(
            row=5,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_emergency_var = tk.StringVar(master=popup, value="0")
        create_emergency_entry = ttk.Entry(
            create_frame,
            textvariable=create_emergency_var,
            width=10,
        )
        create_emergency_entry.grid(
            row=5,
            column=1,
            sticky="w",
            padx=(0, 10),
            pady=4,
        )

        # IsDiscontinued (y/n)
        ttk.Label(
            create_frame,
            text="Is discontinued (y/n):",
        ).grid(
            row=6,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_is_discontinued_var = tk.StringVar(master=popup, value="n")
        create_is_discontinued_entry = ttk.Entry(
            create_frame,
            textvariable=create_is_discontinued_var,
            width=5,
        )
        create_is_discontinued_entry.grid(
            row=6,
            column=1,
            sticky="w",
            padx=(0, 10),
            pady=4,
        )

        # ItemDescription (pre-filled from order)
        ttk.Label(
            create_frame,
            text="Item description:",
        ).grid(
            row=7,
            column=0,
            sticky="nw",
            padx=(10, 8),
            pady=4,
        )
        create_item_description_text = tk.Text(
            create_frame,
            height=3,
            wrap="word",
        )
        create_item_description_text.grid(
            row=7,
            column=1,
            sticky="ew",
            padx=(0, 10),
            pady=4,
        )
        item_descrip_value = pending_row.get("ItemDescrip") or ""
        create_item_description_text.insert("1.0", str(item_descrip_value))

        # UnitOfMeasure (pre-filled from order)
        ttk.Label(
            create_frame,
            text="Unit of measure:",
        ).grid(
            row=8,
            column=0,
            sticky="w",
            padx=(10, 8),
            pady=4,
        )
        create_uom_var = tk.StringVar(master=popup)
        uom_value = pending_row.get("UOM") or ""
        create_uom_var.set(str(uom_value))
        create_uom_entry = ttk.Entry(
            create_frame,
            textvariable=create_uom_var,
        )
        create_uom_entry.grid(
            row=8,
            column=1,
            sticky="ew",
            padx=(0, 10),
            pady=4,
        )

        def resolve_vendor_id(product_name):
            """
            Resolve the vendor for the selected or newly created product.
            """
            supplier_name = str(
                pending_row.get("SupplierName", "")
                or ""
            ).strip()

            vendor_id = self.controller.find_vendor_id_for_pending_order(
                supplier_name=supplier_name,
                product_name=product_name,
                conn=conn,
            )

            if vendor_id is not None:
                return int(vendor_id)

            vendor_id = self.controller.vendors.resolve_pending_vendor(
                product_name=product_name,
                supplier_name=supplier_name,
                pending_row=pending_row,
                parent=popup,
                conn=conn,
            )
            
            if vendor_id is None:
                return None

            return int(vendor_id)

        # Button to create the product
        def create_product_from_order():
            """
            Validate inputs, create the product, and use its ProductName
            for this pending order.
            """
            product_name = create_product_name_var.get().strip()
            station = create_station_var.get().strip()
            is_consumable = create_is_consumable_var.get().strip().lower()
            low_supply = create_low_supply_var.get().strip()
            emergency = create_emergency_var.get().strip()
            is_discontinued = create_is_discontinued_var.get().strip().lower()
            item_description = create_item_description_text.get("1.0", "end").strip()
            unit_of_measure = create_uom_var.get().strip()

            if not product_name:
                messagebox.showerror(
                    "Missing Product Name",
                    "Product name is required.",
                    parent=popup,
                )
                create_product_name_entry.focus_set()
                return

            if not station:
                messagebox.showerror(
                    "Missing Station",
                    "Station is required.",
                    parent=popup,
                )
                create_station_entry.focus_set()
                return

            if is_consumable not in {"y", "n"}:
                messagebox.showerror(
                    "Invalid Consumable Flag",
                    "Is consumable must be 'y' or 'n'.",
                    parent=popup,
                )
                create_is_consumable_entry.focus_set()
                return

            if is_discontinued not in {"y", "n"}:
                messagebox.showerror(
                    "Invalid Discontinued Flag",
                    "Is discontinued must be 'y' or 'n'.",
                    parent=popup,
                )
                create_is_discontinued_entry.focus_set()
                return

            if not unit_of_measure:
                messagebox.showerror(
                    "Missing Unit of Measure",
                    "Unit of measure is required.",
                    parent=popup,
                )
                create_uom_entry.focus_set()
                return

            if not item_description:
                messagebox.showerror(
                    "Missing Item Description",
                    "Item description is required.",
                    parent=popup,
                )
                create_item_description_text.focus_set()
                return

            try:
                # Let the model/DB enforce numeric and CHECK constraints.
                product = self.controller.create_product_from_pending_order(
                    conn=conn,
                    product_name=product_name,
                    unit_of_measure=unit_of_measure,
                    item_description=item_description,
                    station=station,
                    is_consumable=is_consumable,
                    low_supply_count=low_supply,
                    emergency_count=emergency,
                    is_discontinued=is_discontinued,
                )
            except Exception as error:
                messagebox.showerror(
                    "Create Product Failed",
                    f"Could not create product:\n{error}",
                    parent=popup,
                )
                return

            vendor_id = resolve_vendor_id(
                product["ProductName"]
            )

            if vendor_id is None:
                messagebox.showwarning(
                    "Vendor Required",
                    (
                        "A vendor must be selected before this product can "
                        "be used for the pending order."
                    ),
                    parent=popup,
                )
                return

            result["product_name"] = product["ProductName"]
            result["vendor_id"] = vendor_id

            popup.destroy()
            
        create_button = ttk.Button(
            create_frame,
            text="Create Product from this Order",
            command=create_product_from_order,
        )
        create_button.grid(
            row=9,
            column=0,
            columnspan=2,
            sticky="e",
            padx=10,
            pady=(8, 10),
        )
        
        # --------------------------------------------------------------
        # Buttons: Skip, Cancel, Confirm
        # --------------------------------------------------------------

        button_frame = ttk.Frame(popup)
        button_frame.grid(
            row=4,
            column=0,
            sticky="ew",
            padx=20,
            pady=(10, 20),
        )
        button_frame.columnconfigure(0, weight=1)

        def on_skip():
            """
            Skip this order entirely; caller should ignore this Excel row.
            """
            result["product_name"] = SKIP_ORDER
            popup.destroy()

        def on_cancel():
            """
            Cancel naming; caller should treat this as a cancelled import.
            """
            result["product_name"] = None
            popup.destroy()

        def on_confirm():
            """
            Validate and return an existing product name.
            """
            entered = product_name_var.get().strip()
            if not entered:
                messagebox.showerror(
                    "Product Required",
                    "Please select an existing product name, or skip this order.",
                    parent=popup,
                )
                product_entry.focus_set()
                return

            # Exact match ignoring case.
            matching = next(
                (
                    name
                    for name in all_product_names
                    if name.casefold() == entered.casefold()
                ),
                None,
            )

            if matching is None:
                messagebox.showerror(
                    "Invalid Product",
                    (
                        "The entered name does not match any existing product.\n"
                        "Please choose from the suggestion list."
                    ),
                    parent=popup,
                )
                product_entry.focus_set()
                return

            vendor_id = resolve_vendor_id(matching)

            if vendor_id is None:
                messagebox.showwarning(
                    "Vendor Required",
                    (
                        "A vendor must be selected before this purchase order "
                        "can be imported."
                    ),
                    parent=popup,
                )
                return

            result["product_name"] = matching
            result["vendor_id"] = vendor_id

            popup.destroy()

        ttk.Button(
            button_frame,
            text="Skip this Order",
            command=on_skip,
        ).grid(
            row=0,
            column=1,
            padx=(0, 10),
        )

        ttk.Button(
            button_frame,
            text="Cancel",
            command=on_cancel,
        ).grid(
            row=0,
            column=2,
            padx=(0, 10),
        )

        ttk.Button(
            entry_frame,
            text="Use Existing Product",
            command=on_confirm,
        ).grid(
            row=2,
            column=1,
            sticky="e",
            padx=(0, 10),
            pady=(0, 10),
        )

        popup.wait_window()

        return result["product_name"]

    def ask_for_new_product_from_order(self, pending_row, conn):
        """
        Create a new Product using values from a pending-order row.

        ItemDescription and UnitOfMeasure are taken from the imported
        order and cannot be edited here.

        Returns:
            str | None:
                The newly created ProductName, or None if cancelled.
        """
        if not pending_row:
            return None

        parent = getattr(self, "tab", None)

        if parent is not None and parent.winfo_exists():
            parent = parent.winfo_toplevel()
        else:
            parent = tk._default_root

        if parent is None or not parent.winfo_exists():
            raise RuntimeError(
                "A Tk root window is required before creating a product."
            )

        item_description = str(
            pending_row.get("ItemDescrip", "")
            or ""
        ).strip()

        unit_of_measure = str(
            pending_row.get("UOM", "")
            or ""
        ).strip()

        if not item_description:
            messagebox.showerror(
                "Cannot Create Product",
                "The order has no item description.",
                parent=parent,
            )
            return None

        if not unit_of_measure:
            messagebox.showerror(
                "Cannot Create Product",
                "The order has no unit of measure.",
                parent=parent,
            )
            return None

        popup = tk.Toplevel(parent)
        popup.title("Create Product from Order")
        popup.transient(parent)
        popup.resizable(False, False)

        self._center_popup(
            popup,
            620,
            520,
        )

        popup.columnconfigure(1, weight=1)

        result = {
            "product_name": None,
        }

        product_name_var = tk.StringVar(master=popup)
        station_var = tk.StringVar(master=popup)
        is_consumable_var = tk.StringVar(
            master=popup,
            value="n",
        )
        low_supply_count_var = tk.StringVar(
            master=popup,
            value="0",
        )
        emergency_count_var = tk.StringVar(
            master=popup,
            value="0",
        )
        is_discontinued_var = tk.StringVar(
            master=popup,
            value="n",
        )

        ttk.Label(
            popup,
            text=(
                "Create a new product using the imported order details.\n"
                "The product will be available immediately after creation."
            ),
            justify="left",
            wraplength=560,
        ).grid(
            row=0,
            column=0,
            columnspan=2,
            sticky="w",
            padx=20,
            pady=(20, 15),
        )

        def add_field(
            row,
            label,
            variable,
            state="normal",
        ):
            ttk.Label(
                popup,
                text=label,
            ).grid(
                row=row,
                column=0,
                sticky="w",
                padx=(20, 10),
                pady=6,
            )

            entry = ttk.Entry(
                popup,
                textvariable=variable,
                state=state,
            )

            entry.grid(
                row=row,
                column=1,
                sticky="ew",
                padx=(0, 20),
                pady=6,
            )

            return entry

        add_field(
            1,
            "Product name:",
            product_name_var,
        )

        add_field(
            2,
            "Item description:",
            tk.StringVar(
                master=popup,
                value=item_description,
            ),
            state="readonly",
        )

        add_field(
            3,
            "Unit of measure:",
            tk.StringVar(
                master=popup,
                value=unit_of_measure,
            ),
            state="readonly",
        )

        station_entry = add_field(
            4,
            "Station:",
            station_var,
        )

        ttk.Label(
            popup,
            text="Consumable:",
        ).grid(
            row=5,
            column=0,
            sticky="w",
            padx=(20, 10),
            pady=6,
        )

        ttk.Combobox(
            popup,
            textvariable=is_consumable_var,
            values=("n", "y"),
            state="readonly",
            width=18,
        ).grid(
            row=5,
            column=1,
            sticky="w",
            padx=(0, 20),
            pady=6,
        )

        add_field(
            6,
            "Low supply count:",
            low_supply_count_var,
        )

        add_field(
            7,
            "Emergency count:",
            emergency_count_var,
        )

        ttk.Label(
            popup,
            text="Discontinued:",
        ).grid(
            row=8,
            column=0,
            sticky="w",
            padx=(20, 10),
            pady=6,
        )

        ttk.Combobox(
            popup,
            textvariable=is_discontinued_var,
            values=("n", "y"),
            state="readonly",
            width=18,
        ).grid(
            row=8,
            column=1,
            sticky="w",
            padx=(0, 20),
            pady=6,
        )

        button_frame = ttk.Frame(popup)
        button_frame.grid(
            row=9,
            column=0,
            columnspan=2,
            sticky="e",
            padx=20,
            pady=(20, 20),
        )

        def cancel():
            result["product_name"] = None
            popup.destroy()

        def create_product():
            product_name = product_name_var.get().strip()
            station = station_var.get().strip()

            if not product_name:
                messagebox.showerror(
                    "Invalid Product",
                    "Product name is required.",
                    parent=popup,
                )
                return

            if not station:
                messagebox.showerror(
                    "Invalid Product",
                    "Station is required.",
                    parent=popup,
                )
                return

            try:
                low_supply_count = int(
                    low_supply_count_var.get().strip()
                )
                emergency_count = int(
                    emergency_count_var.get().strip()
                )
            except ValueError:
                messagebox.showerror(
                    "Invalid Counts",
                    "Supply counts must be whole numbers.",
                    parent=popup,
                )
                return

            if low_supply_count < 0 or emergency_count < 0:
                messagebox.showerror(
                    "Invalid Counts",
                    "Supply counts cannot be negative.",
                    parent=popup,
                )
                return

            if low_supply_count < emergency_count:
                messagebox.showerror(
                    "Invalid Counts",
                    (
                        "Low supply count must be greater than or equal "
                        "to emergency count."
                    ),
                    parent=popup,
                )
                return

            try:
                created_product = self.controller.create_product_from_pending_order(
                    conn=conn,
                    product_name=create_product_name_var.get(),
                    unit_of_measure=unit_of_measure,
                    item_description=item_description,
                    station=create_station_var.get(),
                    is_consumable=create_is_consumable_var.get(),
                    low_supply_count=create_low_supply_var.get(),
                    emergency_count=create_emergency_var.get(),
                    is_discontinued=create_is_discontinued_var.get(),
                )
            except sqlite3.IntegrityError as error:
                message = str(error)

                if "ProductName" in message:
                    message = (
                        "That product name already exists. "
                        "Choose a different name."
                    )
                elif "BarcodeContains" in message:
                    message = (
                        "The generated barcode placeholder already exists. "
                        "Please try again."
                    )
                else:
                    message = (
                        "The product could not be created because one "
                        "of its values violates the Products table rules."
                    )

                messagebox.showerror(
                    "Product Not Created",
                    message,
                    parent=popup,
                )
                return

            except ValueError as error:
                messagebox.showerror(
                    "Invalid Product",
                    str(error),
                    parent=popup,
                )
                return

            except Exception as error:
                messagebox.showerror(
                    "Product Not Created",
                    f"Could not create the product:\n{error}",
                    parent=popup,
                )
                return

            result["product_name"] = created_product["ProductName"]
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
            text="Create Product",
            command=create_product,
        ).pack(
            side="right",
        )

        popup.protocol(
            "WM_DELETE_WINDOW",
            cancel,
        )

        product_name_entry = popup.grid_slaves(
            row=1,
            column=1,
        )[0]

        product_name_entry.focus_set()

        popup.grab_set()
        popup.wait_window()

        return result["product_name"]

    def ask_for_vendor_id(
    self,
    supplier_name,
    product_name,
):
        """
        Open the VendorsMVC selection UI and return the selected
        ProductVendorDetails.id.
        """
        # This must call the existing VendorsMVC view/controller API.
        # It must return ProductVendorDetails.id, not VendorNumber.
        raise NotImplementedError(
            "Connect this method to the existing VendorsMVC vendor "
            "selection dialog."
        )

    def _build_pending_order_details(self, parent, pending_row, row=0):
        """
        Render a read-only purchase-order summary.

        Args:
            parent:
                The container widget.

            pending_row (dict):
                The pending-order row.

            row (int):
                The grid row to place the frame in.

        Returns:
            ttk.LabelFrame: The populated details frame.
        """
        details_frame = ttk.LabelFrame(
            parent,
            text="Purchase Order Details",
        )

        details_frame.grid(
            row=row,
            column=0,
            sticky="ew",
            padx=20,
            pady=(0, 10),
        )

        details_frame.columnconfigure(1, weight=1)

        detail_fields = (
            ("PONum", "PO Number"),
            ("Line", "Line"),
            ("PODate", "PO Date"),
            ("SupplierName", "Supplier"),
            ("ALSItem#", "ALS Item Number"),
            ("SupplItem#", "Supplier Item Number"),
            ("ItemDescrip", "Item Description"),
            ("OrdQty", "Ordered Quantity"),
            ("UnitPrice", "Unit Price"),
            ("Curr", "Currency"),
            ("UOM", "Unit of Measure"),
            ("Requestor", "Requestor"),
            ("ReqNum", "Requisition"),
            ("Buyer", "Buyer"),
            ("Location", "Location"),
            ("Dept", "Department"),
        )

        for row_index, (key, label_text) in enumerate(detail_fields):
            value = pending_row.get(key)

            if value is None or str(value).strip() == "":
                continue

            ttk.Label(
                details_frame,
                text=f"{label_text}:",
                font=("TkDefaultFont", 9, "bold"),
            ).grid(
                row=row_index,
                column=0,
                sticky="nw",
                padx=(10, 8),
                pady=3,
            )

            ttk.Label(
                details_frame,
                text=str(value),
                wraplength=500,
                justify="left",
            ).grid(
                row=row_index,
                column=1,
                sticky="nw",
                padx=(0, 10),
                pady=3,
            )

        return details_frame

    def create_pending_table(self, notebook):
        """
        Create the Purchase Orders tab and grid the PendingReceipts table.
        """
        if self.tab is not None and self.tab.winfo_exists():
            if self.tab.master is notebook:
                return self.tab

            raise ValueError(
                "A Purchase Orders tab already exists in another "
                "notebook."
            )

        self.tab = ttk.Frame(notebook)

        notebook.add(
            self.tab,
            text="Purchase Orders",
        )

        self.tab.columnconfigure(0, weight=1)
        self.tab.rowconfigure(1, weight=1)

        # --------------------------------------------------------------
        # Action bar
        # --------------------------------------------------------------

        action_frame = ttk.Frame(self.tab)

        action_frame.grid(
            row=0,
            column=0,
            sticky="ew",
            padx=10,
            pady=(10, 0),
        )

        action_frame.columnconfigure(0, weight=1)

        ttk.Button(
            action_frame,
            text="Import Orders",
            command=self.choose_and_import_orders,
        ).grid(
            row=0,
            column=1,
            sticky="e",
        )

        # --------------------------------------------------------------
        # Pending receipts table
        # --------------------------------------------------------------

        table_frame = ttk.Frame(self.tab)

        table_frame.grid(
            row=1,
            column=0,
            sticky="nsew",
            padx=10,
            pady=10,
        )

        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        widget = (
            RelationWidgetBuilder()
            .default_search_text("")
            .simple_search_field("PONum")
            .relation_name("PendingReceipts")
            .labels(["Admin"])
            .parent(table_frame)
            .order_by("ProductName ASC, PONum ASC")
            .is_view(True)
            .build()
        )

        widget.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        self.relation_widgets = [widget]

        return self.tab

