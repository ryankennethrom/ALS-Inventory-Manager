import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from relation_widget_builder import RelationWidgetBuilder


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
        Create the Purchase Orders tab.

        The Import Orders button is placed on the main tab, above
        and outside the purchase-order subtabs.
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
            "Waiting to be received",
        )

        self._build_relation_subtab(
            self.inner_notebook,
            "Recently received",
        )

        self._build_relation_subtab(
            self.inner_notebook,
            "Recently cancelled",
        )

        self._build_relation_subtab(
            self.inner_notebook,
            "All",
        )

        return self.tab

    def _build_relation_subtab(self, notebook, title):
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
            .relation_name("Pending")
            .labels(["Admin"])
            .parent(frame)
            .order_by("Id DESC")
            .is_view(False)
            .build()
        )

        widget.grid(
            row=0,
            column=0,
            sticky="nsew",
        )

        self.relation_widgets.append(widget)

        return frame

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

        ttk.Label(
            popup,
            text=(
                "We are expecting an order for this product.\n\n"
                f"Product: {product_name}\n"
                f"Expected description: {item_description}"
            ),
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
            text="This is outdated",
            command=mark_outdated,
        ).grid(
            row=0,
            column=1,
            padx=(0, 10),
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

        The user can double-click a PO to select it or choose
        "Log with external PONumber".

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

        # Remove the title bar, including the X button.
        # popup.overrideredirect(True)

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
            yscrollcommand=scrollbar.set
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
            Return the selected PO using the standard response shape.
            """
            selection = tree.selection()

            if not selection:
                return

            response["Response"] = "PO selected"
            response["PendingId"] = int(
                selection[0]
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

        popup.wait_window()

        return response