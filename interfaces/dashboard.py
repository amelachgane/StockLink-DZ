
import os
import sys
import customtkinter as ctk
from tkinter import messagebox

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from database.connection import get_connection
from database.notifications import count_unread_notifications
from database.history import get_history

from interfaces.products import ProductsApp
from interfaces.stock import StockApp
from interfaces.notifications import NotificationsApp
from interfaces.users import UsersApp
from interfaces.inter_hospital import InterHospitalApp
from interfaces.received_requests import ReceivedRequestsApp


# ---------------- COULEURS ----------------

ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
CORAL = "#FF8051"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
LIGHT_ORANGE = "#FFF0E7"
GREY = "#806C6C"
GREEN = "#27865C"


class DashboardApp(ctk.CTkToplevel):

    def __init__(self, parent, user, on_logout=None):
        super().__init__(parent)

        self.user = user
        self.on_logout = on_logout
        self.current_page = None

        self.title("StockLink DZ | Tableau de bord")
        self.geometry("1250x750")
        self.minsize(1050, 650)
        self.configure(fg_color=LIGHT_BG)

        self.create_interface()
        self.show_dashboard()

        self.protocol("WM_DELETE_WINDOW", self.logout)

        self.after(150, lambda: self.state("zoomed"))

    # ---------------- INTERFACE ----------------

    def create_interface(self):

        self.sidebar = ctk.CTkFrame(
            self,
            width=240,
            corner_radius=0,
            fg_color=DARK_BURGUNDY
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        self.create_sidebar()

        self.main_frame = ctk.CTkFrame(
            self,
            fg_color=LIGHT_BG,
            corner_radius=0
        )
        self.main_frame.pack(
            side="right",
            fill="both",
            expand=True
        )

    # ---------------- SIDEBAR ----------------

    def create_sidebar(self):

        ctk.CTkLabel(
            self.sidebar,
            text="✚",
            font=("Arial", 42, "bold"),
            text_color=ORANGE
        ).pack(pady=(35, 0))

        ctk.CTkLabel(
            self.sidebar,
            text="StockLink DZ",
            font=("Arial", 23, "bold"),
            text_color=WHITE
        ).pack(pady=(5, 0))

        ctk.CTkLabel(
            self.sidebar,
            text="HÔPITAL PLATEAU",
            font=("Arial", 11, "bold"),
            text_color=ORANGE
        ).pack(pady=(5, 35))

        self.create_nav_button(
            "Tableau de bord",
            self.show_dashboard
        )

        self.create_nav_button(
            "Produits",
            self.show_products
        )

        self.create_nav_button(
            "Gestion du stock",
            self.show_stock
        )

        # Échanges inter-hôpitaux

        self.create_nav_button(
            "Échanges inter-hôpitaux",
            self.show_exchanges
        )

        # Demandes reçues

        self.create_nav_button(
            "Demandes reçues",
            self.show_received_requests
        )

        # Notifications avec compteur

        notification_container = ctk.CTkFrame(
            self.sidebar,
            fg_color="transparent"
        )
        notification_container.pack(
            fill="x",
            padx=15,
            pady=4
        )

        notification_container.grid_columnconfigure(0, weight=1)

        self.notifications_button = ctk.CTkButton(
            notification_container,
            text="Notifications",
            anchor="w",
            height=45,
            corner_radius=9,
            fg_color="transparent",
            hover_color=BURGUNDY,
            text_color=WHITE,
            font=("Arial", 13),
            command=self.show_notifications
        )
        self.notifications_button.grid(
            row=0,
            column=0,
            sticky="ew"
        )

        self.notification_badge = ctk.CTkLabel(
            notification_container,
            text="0",
            width=25,
            height=25,
            corner_radius=20,
            fg_color=RED,
            text_color=WHITE,
            font=("Arial", 11, "bold")
        )

        # Historique

        self.create_nav_button(
            "Historique",
            self.show_history
        )

        # Gestion des utilisateurs : admin uniquement

        if self.user["role"] == "admin":

            self.create_nav_button(
                "Utilisateurs",
                self.show_users
            )

        ctk.CTkFrame(
            self.sidebar,
            height=2,
            fg_color="#87535A"
        ).pack(fill="x", padx=20, pady=(30, 15))

        ctk.CTkLabel(
            self.sidebar,
            text=self.user["full_name"],
            font=("Arial", 13, "bold"),
            text_color=WHITE,
            wraplength=190
        ).pack(pady=5)

        ctk.CTkLabel(
            self.sidebar,
            text=self.user["role"].upper(),
            font=("Arial", 11),
            text_color=ORANGE
        ).pack(pady=3)

        ctk.CTkButton(
            self.sidebar,
            text="↪ Déconnexion",
            height=42,
            corner_radius=10,
            fg_color=BURGUNDY,
            hover_color=RED,
            text_color=WHITE,
            font=("Arial", 13, "bold"),
            command=self.logout
        ).pack(side="bottom", fill="x", padx=20, pady=25)

        self.update_notification_badge()

    def create_nav_button(self, text, command):

        ctk.CTkButton(
            self.sidebar,
            text=text,
            anchor="w",
            height=45,
            corner_radius=9,
            fg_color="transparent",
            hover_color=BURGUNDY,
            text_color=WHITE,
            font=("Arial", 13),
            command=command
        ).pack(fill="x", padx=15, pady=4)

    # ---------------- NOTIFICATIONS ----------------

    def update_notification_badge(self):

        unread = count_unread_notifications(
            self.user["id"]
        )

        if self.user["role"] == "admin" and unread > 0:

            self.notification_badge.configure(
                text=str(unread)
            )

            self.notification_badge.grid(
                row=0,
                column=1,
                padx=(0, 10)
            )

        else:
            self.notification_badge.grid_forget()

    # ---------------- NAVIGATION ----------------

    def clear_main_frame(self):

        for widget in self.main_frame.winfo_children():
            widget.destroy()

    # ---------------- TABLEAU DE BORD ----------------

    def show_dashboard(self):

        self.clear_main_frame()
        self.current_page = "dashboard"

        header = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        header.pack(fill="x", padx=35, pady=(30, 15))

        ctk.CTkLabel(
            header,
            text="Tableau de bord",
            font=("Arial", 28, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="↻ Actualiser",
            width=120,
            height=38,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=self.refresh_dashboard
        ).pack(side="right")

        ctk.CTkLabel(
            self.main_frame,
            text=f"Bienvenue, {self.user['full_name']} ! Voici la situation de votre établissement.",
            font=("Arial", 14),
            text_color=GREY
        ).pack(anchor="w", padx=35, pady=(0, 25))

        self.stats_frame = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        self.stats_frame.pack(fill="x", padx=25)

        self.total_label = self.create_stat_card(
            "Total des produits", "0", BURGUNDY, 0
        )

        self.low_label = self.create_stat_card(
            "Stock faible", "0", ORANGE, 1
        )

        self.out_label = self.create_stat_card(
            "Rupture de stock", "0", RED, 2
        )

        self.notification_label = self.create_stat_card(
            "Notifications non lues", "0", CORAL, 3
        )

        section = ctk.CTkFrame(
            self.main_frame,
            fg_color=WHITE,
            corner_radius=15,
            border_width=1,
            border_color="#F0D6CF"
        )
        section.pack(
            fill="both",
            expand=True,
            padx=35,
            pady=25
        )

        ctk.CTkLabel(
            section,
            text="État des stocks",
            font=("Arial", 19, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", padx=20, pady=(20, 10))

        self.stock_frame = ctk.CTkScrollableFrame(
            section,
            fg_color=WHITE
        )
        self.stock_frame.pack(
            fill="both",
            expand=True,
            padx=15,
            pady=10
        )

        self.refresh_dashboard()

    # ---------------- PRODUITS ----------------

    def show_products(self):

        self.clear_main_frame()
        self.current_page = "products"

        self.products_page = ProductsApp(
            self.main_frame,
            on_data_changed=self.refresh_dashboard
        )

        self.products_page.pack(
            fill="both",
            expand=True
        )

    # ---------------- STOCK ----------------

    def show_stock(self):

        self.clear_main_frame()
        self.current_page = "stock"

        self.stock_page = StockApp(
            self.main_frame,
            on_data_changed=self.refresh_dashboard,
            user=self.user
        )

        self.stock_page.pack(
            fill="both",
            expand=True
        )

    # ---------------- ÉCHANGES INTER-HÔPITAUX ----------------

    def show_exchanges(self):

        self.clear_main_frame()
        self.current_page = "exchanges"

        self.exchanges_page = InterHospitalApp(
            self.main_frame,
            user=self.user
        )

        self.exchanges_page.pack(
            fill="both",
            expand=True
        )

    # ---------------- DEMANDES REÇUES ----------------

    def show_received_requests(self):

        self.clear_main_frame()
        self.current_page = "received_requests"

        self.received_requests_page = ReceivedRequestsApp(
            self.main_frame,
            user=self.user
        )

        self.received_requests_page.pack(
            fill="both",
            expand=True
        )

    # ---------------- NOTIFICATIONS ----------------

    def show_notifications(self):

        self.clear_main_frame()
        self.current_page = "notifications"

        self.notifications_page = NotificationsApp(
            self.main_frame,
            user=self.user,
            on_data_changed=self.refresh_notification_count
        )

        self.notifications_page.pack(
            fill="both",
            expand=True
        )

        self.update_notification_badge()

    # ---------------- GESTION UTILISATEURS ----------------

    def show_users(self):

        if self.user["role"] != "admin":

            messagebox.showerror(
                "Accès refusé",
                "Seul un administrateur peut gérer les utilisateurs.",
                parent=self
            )
            return

        self.clear_main_frame()
        self.current_page = "users"

        self.users_page = UsersApp(
            self.main_frame,
            user=self.user
        )

        self.users_page.pack(
            fill="both",
            expand=True
        )

    # ---------------- HISTORIQUE ----------------

    def show_history(self):

        self.clear_main_frame()
        self.current_page = "history"

        header = ctk.CTkFrame(
            self.main_frame,
            fg_color="transparent"
        )
        header.pack(fill="x", padx=35, pady=(30, 15))

        ctk.CTkLabel(
            header,
            text="Historique des opérations",
            font=("Arial", 28, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="↻ Actualiser",
            width=120,
            height=38,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=self.show_history
        ).pack(side="right")

        ctk.CTkLabel(
            self.main_frame,
            text="Consultez les mouvements de stock effectués dans votre établissement.",
            font=("Arial", 13),
            text_color=GREY
        ).pack(anchor="w", padx=38, pady=(0, 15))

        table_container = ctk.CTkFrame(
            self.main_frame,
            fg_color=WHITE,
            corner_radius=15,
            border_width=1,
            border_color="#F0D6CF"
        )
        table_container.pack(
            fill="both",
            expand=True,
            padx=35,
            pady=(0, 25)
        )

        table = ctk.CTkScrollableFrame(
            table_container,
            fg_color=WHITE
        )
        table.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        columns = [
            ("Date", 2),
            ("Opération", 1),
            ("Utilisateur", 2),
            ("Détails", 5)
        ]

        for col, (_, weight) in enumerate(columns):
            table.grid_columnconfigure(
                col,
                weight=weight,
                uniform="history_table"
            )

        for col, (title, _) in enumerate(columns):
            ctk.CTkLabel(
                table,
                text=title,
                font=("Arial", 12, "bold"),
                text_color=DARK_BURGUNDY,
                fg_color=LIGHT_ORANGE,
                corner_radius=7
            ).grid(
                row=0,
                column=col,
                sticky="nsew",
                padx=4,
                pady=(0, 8),
                ipady=12
            )

        history = get_history()

        if not history:
            ctk.CTkLabel(
                table,
                text="Aucune opération enregistrée pour le moment.",
                font=("Arial", 14),
                text_color=GREY
            ).grid(
                row=1,
                column=0,
                columnspan=4,
                pady=35
            )
            return

        for row_index, item in enumerate(history, start=1):

            action = item["action"] or ""

            if action == "STOCK_IN":
                action_text = "Augmentation"
                action_color = GREEN

            elif action == "STOCK_OUT":
                action_text = "Diminution"
                action_color = RED

            else:
                action_text = action
                action_color = BURGUNDY

            date_value = item["action_date"]

            if date_value:
                date_text = date_value.strftime("%d/%m/%Y %H:%M")
            else:
                date_text = "-"

            values = [
                date_text,
                action_text,
                item["actor"] or "Non renseigné",
                item["details"] or "-"
            ]

            for col, value in enumerate(values):

                ctk.CTkLabel(
                    table,
                    text=value,
                    font=("Arial", 11),
                    text_color=(
                        action_color if col == 1
                        else DARK_BURGUNDY
                    ),
                    fg_color="#FFFCFA",
                    corner_radius=6,
                    anchor="w",
                    wraplength=400
                ).grid(
                    row=row_index,
                    column=col,
                    sticky="nsew",
                    padx=4,
                    pady=4,
                    ipady=12
                )

    # ---------------- CARTES STATISTIQUES ----------------

    def create_stat_card(self, title, value, color, column):

        card = ctk.CTkFrame(
            self.stats_frame,
            fg_color=WHITE,
            corner_radius=14,
            border_width=1,
            border_color="#F0D6CF"
        )

        card.grid(
            row=0,
            column=column,
            padx=10,
            pady=5,
            sticky="nsew"
        )

        self.stats_frame.grid_columnconfigure(
            column,
            weight=1,
            uniform="stat_cards"
        )

        ctk.CTkLabel(
            card,
            text=title,
            font=("Arial", 12),
            text_color=GREY
        ).pack(padx=10, pady=(18, 5))

        value_label = ctk.CTkLabel(
            card,
            text=value,
            font=("Arial", 30, "bold"),
            text_color=color
        )
        value_label.pack(pady=(0, 18))

        return value_label

    # ---------------- ACTUALISATION ----------------

    def refresh_notification_count(self):

        unread = count_unread_notifications(
            self.user["id"]
        )

        self.update_notification_badge()

        if self.current_page == "dashboard":
            self.notification_label.configure(
                text=str(unread)
            )

    def refresh_dashboard(self):

        if self.current_page != "dashboard":
            return

        conn = get_connection()

        if conn is None:
            messagebox.showerror(
                "Erreur",
                "Impossible de se connecter à la base de données.",
                parent=self
            )
            return

        cursor = None

        try:
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "SELECT COUNT(*) AS total FROM products"
            )
            total = cursor.fetchone()["total"]

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM stock
                WHERE quantity > 0
                AND quantity <= minimum_quantity
            """)
            low_stock = cursor.fetchone()["total"]

            cursor.execute("""
                SELECT COUNT(*) AS total
                FROM stock
                WHERE quantity = 0
            """)
            out_stock = cursor.fetchone()["total"]

            cursor.execute("""
                SELECT p.product_code, p.name,
                       s.quantity, s.minimum_quantity
                FROM products p
                JOIN stock s ON p.id = s.product_id
                ORDER BY p.name
            """)
            products = cursor.fetchall()

            unread = count_unread_notifications(
                self.user["id"]
            )

            self.total_label.configure(text=str(total))
            self.low_label.configure(text=str(low_stock))
            self.out_label.configure(text=str(out_stock))
            self.notification_label.configure(text=str(unread))

            self.update_notification_badge()
            self.display_products(products)

        except Exception as e:
            messagebox.showerror(
                "Erreur",
                f"Impossible de charger les données :\n{e}",
                parent=self
            )

        finally:
            if cursor:
                cursor.close()

            conn.close()

    # ---------------- TABLEAU DES STOCKS ----------------

    def display_products(self, products):

        for widget in self.stock_frame.winfo_children():
            widget.destroy()

        columns = [
            ("Produit", 4),
            ("Code", 2),
            ("Quantité", 1),
            ("État", 1)
        ]

        for col, (_, weight) in enumerate(columns):
            self.stock_frame.grid_columnconfigure(
                col,
                weight=weight,
                uniform="stock_table"
            )

        for col, (title, _) in enumerate(columns):

            ctk.CTkLabel(
                self.stock_frame,
                text=title,
                font=("Arial", 12, "bold"),
                text_color=DARK_BURGUNDY,
                fg_color=LIGHT_ORANGE,
                corner_radius=7,
                anchor="w" if col < 2 else "center"
            ).grid(
                row=0,
                column=col,
                sticky="nsew",
                padx=3,
                pady=(5, 8)
            )

        if not products:

            ctk.CTkLabel(
                self.stock_frame,
                text="Aucun produit enregistré.",
                text_color=GREY
            ).grid(
                row=1,
                column=0,
                columnspan=4,
                pady=25
            )
            return

        for row_index, product in enumerate(products, start=1):

            quantity = product["quantity"]
            minimum = product["minimum_quantity"]

            if quantity == 0:
                status = "Rupture"
                status_color = RED

            elif quantity <= minimum:
                status = "Stock faible"
                status_color = ORANGE

            else:
                status = "Disponible"
                status_color = GREEN

            values = [
                product["name"],
                product["product_code"],
                str(quantity),
                status
            ]

            for col, value in enumerate(values):

                ctk.CTkLabel(
                    self.stock_frame,
                    text=value,
                    font=("Arial", 11),
                    text_color=(
                        status_color if col == 3
                        else DARK_BURGUNDY
                    ),
                    fg_color="#FFFCFA",
                    corner_radius=6,
                    anchor="w" if col < 2 else "center"
                ).grid(
                    row=row_index,
                    column=col,
                    sticky="nsew",
                    padx=3,
                    pady=3
                )

    # ---------------- AUTRES SECTIONS ----------------

    def show_section_message(self, section):

        messagebox.showinfo(
            "StockLink DZ",
            f"La section {section} sera développée dans une prochaine étape.",
            parent=self
        )

    # ---------------- DECONNEXION ----------------

    def logout(self):

        if self.on_logout:
            self.on_logout()

        self.destroy()
