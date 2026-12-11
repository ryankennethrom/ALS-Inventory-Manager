import os
import sys
import shutil
import subprocess
import platform
import time
import psutil
import urllib.parse

import win32event
import win32api
import win32con
import requests
import constants
import certifi

from datetime import date, timedelta

import DB


class Application:
    EXE_NAME = "ALS Inventory Manager.exe"

    DatabasePath = "Resources/Database/data.db"
    MigrationsPath = "Resources/Database/migrations.data"

    HELPER_NAME = "ALS Inventory Helper.exe"
    HELPER_PATH = os.path.join("Resources", "Helper", HELPER_NAME)

    # Configure this environment variable with the organization's webmail URL.
    WEBMAIL_URL = os.environ.get("ALS_WEBMAIL_URL", "")

    class Settings:

        @staticmethod
        def GetLastMonthlyEmail():
            return DB.get_monthly_email_last_sent(None)

        @staticmethod
        def SetMonthlyEmailAsToday():
            DB.set_monthly_email_last_sent(
                None,
                date.today()
            )

        @staticmethod
        def clear_monthly_email_last_sent():
            DB.clear_monthly_email_last_sent()

    @staticmethod
    def get_monthly_report_html() -> str:
        emergency = DB.get_on_emergency()
        low = DB.get_on_low()
        out_of_stock = DB.get_out_of_stock()

        html = f"""
        <html>
        <body style="font-family: Arial, sans-serif;">
            <h1>ALS Inventory Monthly Report</h1>
            <p>Generated: {date.today()}</p>
        """

        def product_table(title, products):
            if not products:
                return f"<h2>{title}</h2><p>None</p>"

            table = f"""
                <h2>{title}</h2>
                <table border="1" cellpadding="5" cellspacing="0">
                    <tr>
                        <th>Product</th>
                        <th>Quantity</th>
                    </tr>
            """

            for product in products:
                table += f"""
                    <tr>
                        <td>{product["ProductName"]}</td>
                        <td>{product["TotalQuantityAvailable"]}</td>
                    </tr>
                """

            table += "</table>"
            return table

        html += product_table(
            "Emergency Stock",
            emergency
        )

        html += product_table(
            "Low Stock",
            low
        )

        html += product_table(
            "Out Of Stock",
            out_of_stock
        )

        html += """
        </body>
        </html>
        """

        return html

    @staticmethod
    def get_monthly_report_webmail() -> str:
        """
        Creates a compact plain-text monthly report for mailto/webmail.

        The report contains the number of items in each stock category and
        is guaranteed to be no longer than 1,000 characters.
        """
        MAX_LENGTH = 1000

        emergency = DB.get_on_emergency()
        low = DB.get_on_low()
        out_of_stock = DB.get_out_of_stock()

        report = "\n".join([
            "ALS Inventory Monthly Report",
            f"Generated: {date.today()}",
            "",
            f"Emergency Stock: {len(emergency)} item(s)",
            f"Low Stock: {len(low)} item(s)",
            f"Out Of Stock: {len(out_of_stock)} item(s)",
        ])

        return report[:MAX_LENGTH]

    @staticmethod
    def should_send_monthly_email():
        def third_monday(year: int, month: int) -> date:
            first_day = date(year, month, 1)

            # Monday = 0
            days_until_monday = (0 - first_day.weekday()) % 7

            first_monday = first_day + timedelta(days=days_until_monday)

            # Third Monday = first Monday + 14 days
            return first_monday + timedelta(days=14)

        last_sent = DB.get_monthly_email_last_sent()
        today = date.today()
        target_date = third_monday(today.year, today.month)

        # Never sent before.
        if last_sent is None:
            return True

        # Not yet reached the third Monday.
        if today < target_date:
            return False

        # Already sent after the trigger date.
        if last_sent >= target_date:
            return False

        return True

    @staticmethod
    def delete_task_if_exists():
        """
        Deletes a Windows Scheduled Task with the same name as the EXE.
        Safe to call even if the task does not exist.
        """
        task_name = "ALS_Inventory_Manager_5min"

        check_cmd = ["schtasks", "/Query", "/TN", task_name]

        result = subprocess.run(
            check_cmd,
            capture_output=True,
            text=True
        )

        if "ERROR:" not in result.stdout:
            print(
                f"Scheduled task '{task_name}' found. Deleting..."
            )

            subprocess.run(
                ["schtasks", "/Delete", "/TN", task_name, "/F"]
            )
        else:
            print(
                f"No scheduled task named '{task_name}' found."
            )

    @staticmethod
    def run_helper_if_not_running():
        """
        Starts ALS Inventory Helper if it is not already running.
        """
        for proc in psutil.process_iter(["name"]):
            if proc.info["name"] == Application.HELPER_NAME:
                print("Helper already running.")
                return

        if os.path.exists(Application.HELPER_PATH):
            print("Starting ALS Inventory Helper...")
            subprocess.Popen([Application.HELPER_PATH])
        else:
            print(
                f"Helper not found at: {Application.HELPER_PATH}"
            )

    @staticmethod
    def run_every_five_minutes():
        exe_path = os.path.abspath(Application.EXE_NAME)
        exe_dir = os.path.dirname(exe_path)
        task_name = "ALS_Inventory_Manager_5min"

        vbs_path = os.path.join(
            exe_dir,
            "Resources/AppRunners/run_app.vbs"
        )

        def register_task(vbs_file_path):
            CREATE_NO_WINDOW = 0x08000000

            subprocess.run(
                [
                    "schtasks",
                    "/Delete",
                    "/TN",
                    task_name,
                    "/F"
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=CREATE_NO_WINDOW,
                shell=False
            )

            subprocess.run(
                [
                    "schtasks",
                    "/Create",
                    "/SC",
                    "MINUTE",
                    "/MO",
                    "30",
                    "/ST",
                    "00:00",
                    "/TN",
                    task_name,
                    "/TR",
                    f'wscript.exe "{vbs_file_path}"',
                    "/RL",
                    "LIMITED",
                    "/RU",
                    os.environ["USERNAME"],
                    "/F"
                ],
                creationflags=CREATE_NO_WINDOW
            )

        def create_vbs_launcher(exe_name, working_directory, vbs_file_path):
            vbs_content = f'''
            Set WshShell = CreateObject("Wscript.Shell")
            WshShell.Run "powershell.exe -WindowStyle Hidden -Command ""Start-Process '{exe_name}' -WorkingDirectory '{working_directory}' -WindowStyle Hidden""", 0, False
            '''

            with open(vbs_file_path, "w", encoding="utf-8") as file:
                file.write(vbs_content)

        create_vbs_launcher(
            Application.EXE_NAME,
            exe_dir,
            vbs_path
        )

        register_task(vbs_path)

    @staticmethod
    def test_send_email() -> bool:
        try:
            response = requests.get(
                "https://api.brevo.com/v3/account",
                headers={
                    "accept": "application/json",
                    "api-key": constants.BREVO_API_KEY
                },
                verify=False,
                timeout=30
            )

            return response.status_code == 200

        except Exception:
            return False

    @staticmethod
    def send_monthly_report():
        recipients = DB.get_monthly_email_recipients()
        body = Application.get_monthly_report_html()

        result = {}

        for recipient in recipients:
            response = Application.send_email(
                "ALS Inventory Monthly Report",
                body,
                recipient
            )

            result[recipient] = response

        return result

    @staticmethod
    def send_email(
        subject: str,
        body: str,
        recipient: str
    ) -> bool:
        url = "https://api.brevo.com/v3/smtp/email"

        headers = {
            "accept": "application/json",
            "api-key": constants.BREVO_API_KEY,
            "content-type": "application/json",
        }

        payload = {
            "sender": {
                "name": "ALS Inventory Manager",
                "email": constants.EMAIL_SENDER,
            },
            "to": [
                {
                    "email": recipient,
                }
            ],
            "subject": subject,
            "htmlContent": body,
        }

        try:
            response = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=30,
                verify=False
            )

            response.raise_for_status()
            return True

        except requests.RequestException as error:
            print(f"Failed to send email: {error}")
            return False

    @staticmethod
    def send_email_delegated(
        subject: str,
        body: str,
        recipient
    ) -> bool:
        """
        Opens the default mail application with a pre-filled email.

        The email application is opened first. The manual-send window is then
        displayed regardless of whether the email application opened
        successfully.

        recipient may be:
            - A single email address
            - A list or tuple of email addresses
        """

        # Normalize one recipient or multiple recipients into a list.
        if isinstance(recipient, str):
            recipients = [recipient]
        else:
            recipients = list(recipient)

        # Remove empty recipients and surrounding whitespace.
        recipients = [
            str(email).strip()
            for email in recipients
            if email and str(email).strip()
        ]

        if not recipients:
            print("No email recipients were provided.")
            return False

        # Encode each recipient individually and join them with commas.
        encoded_recipients = ",".join(
            urllib.parse.quote(
                email,
                safe="@._+-"
            )
            for email in recipients
        )

        query = urllib.parse.urlencode(
            {
                "subject": subject,
                "body": body,
            },
            quote_via=urllib.parse.quote
        )

        mailto_uri = f"mailto:{encoded_recipients}?{query}"

        mail_client_opened = False

        # Try to open the email application first.
        try:
            system = platform.system()

            if system == "Windows":
                os.startfile(mailto_uri)

            elif system == "Darwin":
                subprocess.Popen(["open", mailto_uri])

            else:
                subprocess.Popen(["xdg-open", mailto_uri])

            mail_client_opened = True

        except Exception as error:
            print(f"Failed to open mail client: {error}")

        # Always show the manual-send window afterward.
        Application.show_manual_send_window(
            subject=subject,
            body=body,
            recipient=", ".join(recipients),
            mailto_uri=mailto_uri
        )

        return mail_client_opened

    @staticmethod
    def send_monthly_report_delegated() -> bool:
        """
        Opens one pre-filled email containing all configured recipients.
        """
        recipients = DB.get_monthly_email_recipients()

        if not recipients:
            print("No monthly email recipients were configured.")
            return False

        body = Application.get_monthly_report_webmail()

        return Application.send_email_delegated(
            subject="ALS Inventory Monthly Report",
            body=body,
            recipient=recipients
        )

    @staticmethod
    def show_manual_send_window(
        subject: str,
        body: str,
        recipient: str,
        mailto_uri: str
    ):
        """
        Displays separate copyable fields for recipients, subject, and body.

        The window stays above other applications and cannot be closed using
        the title-bar close button or Alt+F4.

        Clicking "I sent the email" records today's date as the last monthly
        email sent date.

        The status button checks whether the report still needs to be sent.
        """

        import tkinter as tk
        from tkinter import scrolledtext, messagebox

        root = tk.Tk()
        root.title("Send Inventory Report")
        root.geometry("620x680")
        root.resizable(False, False)

        # Keep the window above windows from other applications.
        root.attributes("-topmost", True)
        root.lift()
        root.after(100, root.focus_force)

        # Disable the title-bar X button and Alt+F4.
        root.protocol(
            "WM_DELETE_WINDOW",
            lambda: None
        )

        def copy_to_clipboard(value: str):
            root.clipboard_clear()
            root.clipboard_append(value)
            root.update()

        def create_copyable_field(
            parent,
            label_text,
            value,
            height=1
        ):
            tk.Label(
                parent,
                text=label_text,
                font=("Arial", 10, "bold"),
                anchor="w"
            ).pack(
                padx=15,
                pady=(8, 2),
                anchor="w"
            )

            field_frame = tk.Frame(parent)
            field_frame.pack(
                padx=15,
                fill="x"
            )

            if height == 1:
                text_box = tk.Entry(
                    field_frame,
                    font=("Arial", 10),
                    relief="solid",
                    bd=1
                )

                text_box.insert(0, value)
                text_box.configure(state="readonly")

                text_box.pack(
                    side="left",
                    fill="x",
                    expand=True
                )

            else:
                text_box = scrolledtext.ScrolledText(
                    field_frame,
                    wrap="word",
                    height=height,
                    font=("Arial", 10),
                    relief="solid",
                    bd=1
                )

                text_box.insert("1.0", value)
                text_box.configure(state="disabled")

                text_box.pack(
                    side="left",
                    fill="both",
                    expand=True
                )

            tk.Button(
                field_frame,
                text="Copy",
                width=8,
                command=lambda: copy_to_clipboard(value)
            ).pack(
                side="right",
                padx=(8, 0),
                anchor="n"
            )

            return text_box

        tk.Label(
            root,
            text=(
                "In order to proceed, please send the following email first. "
                "The computer's email app should have opened and constructed "
                "this email automatically."
            ),
            font=("Arial", 11, "bold"),
            wraplength=580,
            justify="left"
        ).pack(
            padx=15,
            pady=(15, 5),
            anchor="w"
        )

        create_copyable_field(
            root,
            "Recipients:",
            recipient,
            height=1
        )

        create_copyable_field(
            root,
            "Subject:",
            subject,
            height=1
        )

        create_copyable_field(
            root,
            "Body:",
            body,
            height=14
        )

        def on_sent():
            try:
                Application.Settings.SetMonthlyEmailAsToday()

            except Exception as error:
                print(
                    f"Failed to record monthly email date: {error}"
                )

            root.destroy()

        def on_check_if_already_sent():
            """
            Checks whether the monthly report still needs to be sent.
            """

            try:
                still_needs_to_be_sent = (
                    Application.should_send_monthly_email()
                )

            except Exception as error:
                messagebox.showerror(
                    "Unable to Check Report Status",
                    f"The report status could not be checked:\n\n{error}",
                    parent=root
                )
                return

            if still_needs_to_be_sent:
                messagebox.showinfo(
                    "Monthly Report Status",
                    "Still need to send email.",
                    parent=root
                )

                # Keep the main window open.
                return

            messagebox.showinfo(
                "Monthly Report Already Sent",
                "Somebody else already sent the report.",
                parent=root
            )

            # Close the manual-send window after the user clicks OK.
            root.destroy()

        def open_mailto_uri():
            system = platform.system()

            if system == "Windows":
                os.startfile(mailto_uri)

            elif system == "Darwin":
                subprocess.Popen(["open", mailto_uri])

            else:
                subprocess.Popen(["xdg-open", mailto_uri])

        def on_reopen_email_app():
            """
            Reopens the existing mailto URI directly.

            This intentionally does not call send_email_delegated(), because
            that method would create another manual-send window.
            """
            try:
                open_mailto_uri()

            except Exception as error:
                messagebox.showerror(
                    "Unable to Open Email App",
                    (
                        "The email application could not be opened:\n\n"
                        f"{error}"
                    ),
                    parent=root
                )

        # First row of buttons.
        first_button_frame = tk.Frame(root)
        first_button_frame.pack(
            padx=15,
            pady=(15, 5),
            fill="x"
        )

        tk.Button(
            first_button_frame,
            text="I sent the email",
            width=18,
            command=on_sent
        ).pack(
            side="left"
        )

        tk.Button(
            first_button_frame,
            text="Reopen email app",
            width=18,
            command=on_reopen_email_app
        ).pack(
            side="right"
        )

        # Status-check button.
        tk.Button(
            root,
            text="Check if somebody else already sent the email",
            width=48,
            command=on_check_if_already_sent
        ).pack(
            padx=15,
            pady=(5, 15)
        )

        root.mainloop()

    @staticmethod
    def is_allowed_to_run():
        maintenance_flag = os.path.join(
            os.getcwd(),
            "AppInMaintenance.txt"
        )

        return not os.path.exists(maintenance_flag)

    @staticmethod
    def kill_all_instance():
        subprocess.Popen(
            [
                "cmd",
                "/c",
                "start",
                "/B",
                "taskkill",
                "/F",
                "/T",
                "/IM",
                f"{Application.EXE_NAME}"
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=0x08000000
        )

    @staticmethod
    def run_on_startup(enable=True):
        """
        Creates or removes a shortcut in the user's Startup folder.
        This ensures the EXE runs at login with the correct working directory.
        """
        app_name = "ALSInventoryManager"

        if getattr(sys, "frozen", False):
            exe_path = sys.executable
        else:
            exe_path = os.path.abspath(sys.argv[0])

        startup_dir = os.path.join(
            os.environ["APPDATA"],
            r"Microsoft\Windows\Start Menu\Programs\Startup"
        )

        shortcut_path = os.path.join(
            startup_dir,
            f"{app_name}.lnk"
        )

        if enable:
            try:
                from win32com.client import Dispatch

                shell = Dispatch("WScript.Shell")
                shortcut = shell.CreateShortCut(shortcut_path)

                shortcut.Targetpath = exe_path
                shortcut.WorkingDirectory = os.path.dirname(exe_path)
                shortcut.IconLocation = exe_path

                shortcut.save()

            except Exception as error:
                print(
                    "Failed to create startup shortcut:",
                    error
                )

        else:
            try:
                if os.path.exists(shortcut_path):
                    os.remove(shortcut_path)

            except Exception as error:
                print(
                    "Failed to remove startup shortcut:",
                    error
                )

    @staticmethod
    def save(save_folder, folder_name):
        """
        Saves the current application and database files.
        """
        target_dir = os.path.join(
            f"Resources/{save_folder}",
            folder_name
        )

        os.makedirs(
            target_dir,
            exist_ok=True
        )

        if getattr(sys, "frozen", False):
            exe_path = sys.executable
        else:
            exe_path = os.path.abspath(sys.argv[0])

        exe_name = os.path.basename(exe_path)

        shutil.copy2(
            exe_path,
            os.path.join(target_dir, exe_name)
        )

        base_dir = os.path.dirname(exe_path)

        db_path = os.path.join(
            base_dir,
            Application.DatabasePath
        )

        migrations_path = os.path.join(
            base_dir,
            Application.MigrationsPath
        )

        if os.path.exists(db_path) and os.path.exists(migrations_path):
            shutil.copy2(
                db_path,
                os.path.join(target_dir, "data.db")
            )

            shutil.copy2(
                migrations_path,
                os.path.join(target_dir, "migrations.data")
            )

        else:
            raise FileNotFoundError(
                "One or both database files were not found."
            )

        return target_dir

    @staticmethod
    def openfile(filepath):
        system = platform.system()

        if system == "Windows":
            os.startfile(filepath)

            time.sleep(0.5)

            try:
                import win32gui
                import win32con

                hwnd = win32gui.GetForegroundWindow()

                win32gui.ShowWindow(
                    hwnd,
                    win32con.SW_RESTORE
                )

                win32gui.SetForegroundWindow(hwnd)

            except ImportError:
                print(
                    "pywin32 not installed; focusing skipped"
                )

        elif system == "Darwin":
            subprocess.call(
                ["open", filepath]
            )

            time.sleep(0.5)

            subprocess.call(
                [
                    "osascript",
                    "-e",
                    (
                        "tell application "
                        "\"System Events\" to set frontmost of "
                        "the first process whose unix id is "
                        "(do shell script \"pgrep -n -f "
                        f"\\\\\"{filepath}\\\\\"\") to true"
                    )
                ]
            )

        else:
            subprocess.call(
                ["xdg-open", filepath]
            )