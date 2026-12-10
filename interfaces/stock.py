
import os
import sys
import customtkinter as ctk
from tkinter import messagebox

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from database.connection import get_connection
from database.notifications import notify_stock_status_change
from database.history import record_history


ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
LIGHT_ORANGE = "#FFF0E7"
GREY = "#806C6C"
GREEN = "#27865C"


class StockApp(ctk.CTkFrame):

    def __init__(self, parent, on_data_changed=None, user=None):
        super().__init__(parent, fg_color=LIGHT_BG)

        self.on_data_changed = on_data_changed
        self.user = user
        self.products = []

        self.columns = [
            ("Produit", 3, 180),
            ("Code", 2, 140),
            ("Catégorie", 2, 120),
            ("Quantité", 1, 85),
            ("Seuil min.", 1, 90),
            ("État", 2, 110),
            ("Opérations", 3, 210)
        ]

        self.create_interface()
        self.load_stock()

    # -------------------------------------------------
    # INTERFACE PRINCIPALE
    # -------------------------------------------------

    def create_interface(self):

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=35, pady=(30, 10))

        ctk.CTkLabel(
            header,
            text="Gestion du stock",
            font=("Arial", 28, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="↻ Actualiser",
            width=120,
            height=40,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=self.load_stock
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text="Consultez les quantités et gérez les augmentations et diminutions de stock.",
            font=("Arial", 13),
            text_color=GREY
        ).pack(anchor="w", padx=38, pady=(0, 20))

        # Statistiques
        self.stats_frame = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        self.stats_frame.pack(fill="x", padx=25, pady=(0, 15))

        self.total_label = self.create_stat(
            "Produits enregistrés", "0", BURGUNDY, 0
        )

        self.low_label = self.create_stat(
            "Stock faible", "0", ORANGE, 1
        )

        self.out_label = self.create_stat(
            "Rupture de stock", "0", RED, 2
        )

        # Recherche
        search_frame = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        search_frame.pack(fill="x", padx=35, pady=(5, 12))

        self.search_entry = ctk.CTkEntry(
            search_frame,
            width=350,
            height=42,
            placeholder_text="Rechercher un produit...",
            fg_color=WHITE,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY
        )
        self.search_entry.pack(side="left")

        self.search_entry.bind(
            "<KeyRelease>",
            lambda event: self.display_stock()
        )

        self.count_label = ctk.CTkLabel(
            self,
            text="0 produit(s)",
            font=("Arial", 13, "bold"),
            text_color=BURGUNDY
        )
        self.count_label.pack(anchor="w", padx=38, pady=(0, 8))

        # Tableau
        self.table_container = ctk.CTkFrame(
            self,
            fg_color=WHITE,
            corner_radius=15,
            border_width=1,
            border_color="#F0D6CF"
        )
        self.table_container.pack(
            fill="both",
            expand=True,
            padx=35,
            pady=(0, 25)
        )

        self.table_frame = ctk.CTkScrollableFrame(
            self.table_container,
            fg_color=WHITE,
            corner_radius=10
        )
        self.table_frame.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        for col, (_, weight, min_width) in enumerate(self.columns):
            self.table_frame.grid_columnconfigure(
                col,
                weight=weight,
                minsize=min_width,
                uniform="stock_table"
            )

    # -------------------------------------------------
    # CARTES STATISTIQUES
    # -------------------------------------------------

    def create_stat(self, title, value, color, column):

        card = ctk.CTkFrame(
            self.stats_frame,
            fg_color=WHITE,
            corner_radius=12,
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
            uniform="stock_stats"
        )

        ctk.CTkLabel(
            card,
            text=title,
            font=("Arial", 12),
            text_color=GREY
        ).pack(pady=(15, 4))

        label = ctk.CTkLabel(
            card,
            text=value,
            font=("Arial", 27, "bold"),
            text_color=color
        )
        label.pack(pady=(0, 15))

        return label

    # -------------------------------------------------
    # CHARGEMENT DU STOCK
    # -------------------------------------------------

    def load_stock(self):

        conn = get_connection()

        if conn is None:
            messagebox.showerror(
                "Erreur",
                "Impossible de se connecter à MySQL.",
                parent=self
            )
            return

        cursor = None

        try:
            cursor = conn.cursor(dictionary=True)

            cursor.execute("""
                SELECT
                    p.id,
                    p.product_code,
                    p.name,
                    p.category,
                    s.quantity,
                    s.minimum_quantity
                FROM products p
                LEFT JOIN stock s
                    ON p.id = s.product_id
                ORDER BY p.name
            """)

            self.products = cursor.fetchall()

            self.update_statistics()
            self.display_stock()

        except Exception as e:
            messagebox.showerror(
                "Erreur",
                f"Impossible de charger le stock :\n{e}",
                parent=self
            )

        finally:
            if cursor:
                cursor.close()

            conn.close()

    # -------------------------------------------------
    # ÉTAT DU STOCK
    # -------------------------------------------------

    def get_status(self, quantity, minimum):

        if quantity == 0:
            return "OUT_OF_STOCK", "Rupture", RED

        if quantity <= minimum:
            return "LOW_STOCK", "Stock faible", ORANGE

        return "IN_STOCK", "Disponible", GREEN

    # -------------------------------------------------
    # STATISTIQUES
    # -------------------------------------------------

    def update_statistics(self):

        total = len(self.products)
        low = 0
        out = 0

        for product in self.products:

            quantity = product["quantity"] or 0
            minimum = product["minimum_quantity"] or 0

            if quantity == 0:
                out += 1

            elif quantity <= minimum:
                low += 1

        self.total_label.configure(text=str(total))
        self.low_label.configure(text=str(low))
        self.out_label.configure(text=str(out))

    # -------------------------------------------------
    # AFFICHAGE DU TABLEAU
    # -------------------------------------------------

    def display_stock(self):

        for widget in self.table_frame.winfo_children():
            widget.destroy()

        search = self.search_entry.get().strip().lower()

        filtered = [
            p for p in self.products
            if search in (p["name"] or "").lower()
            or search in (p["product_code"] or "").lower()
        ]

        self.count_label.configure(
            text=f"{len(filtered)} produit(s)"
        )

        for col, (title, _, _) in enumerate(self.columns):

            ctk.CTkLabel(
                self.table_frame,
                text=title,
                font=("Arial", 12, "bold"),
                text_color=DARK_BURGUNDY,
                fg_color=LIGHT_ORANGE,
                corner_radius=7,
                anchor="center"
            ).grid(
                row=0,
                column=col,
                sticky="nsew",
                padx=4,
                pady=(0, 8),
                ipady=12
            )

        if not filtered:

            ctk.CTkLabel(
                self.table_frame,
                text="Aucun produit trouvé.",
                font=("Arial", 14),
                text_color=GREY
            ).grid(
                row=1,
                column=0,
                columnspan=7,
                pady=30
            )

            return

        for index, product in enumerate(filtered, start=1):
            self.create_stock_row(product, index)

    # -------------------------------------------------
    # AFFICHAGE D'UNE LIGNE
    # -------------------------------------------------

    def create_stock_row(self, product, row_index):

        quantity = product["quantity"] or 0
        minimum = product["minimum_quantity"] or 0

        _, status_text, status_color = self.get_status(
            quantity,
            minimum
        )

        values = [
            product["name"] or "-",
            product["product_code"] or "-",
            product["category"] or "-",
            str(quantity),
            str(minimum),
            status_text
        ]

        for col, value in enumerate(values):

            ctk.CTkLabel(
                self.table_frame,
                text=value,
                font=("Arial", 11),
                text_color=(
                    status_color if col == 5
                    else DARK_BURGUNDY
                ),
                fg_color="#FFFCFA",
                corner_radius=6,
                anchor="w" if col < 3 else "center",
                wraplength=150
            ).grid(
                row=row_index,
                column=col,
                sticky="nsew",
                padx=4,
                pady=4,
                ipady=12
            )

        actions = ctk.CTkFrame(
            self.table_frame,
            fg_color="#FFFCFA",
            corner_radius=6
        )

        actions.grid(
            row=row_index,
            column=6,
            sticky="nsew",
            padx=4,
            pady=4
        )

        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(
            actions,
            text="+ Augmenter",
            height=32,
            fg_color=GREEN,
            hover_color="#176A47",
            font=("Arial", 10, "bold"),
            command=lambda p=product: self.open_operation_dialog(p, "IN")
        ).grid(
            row=0,
            column=0,
            padx=4,
            pady=7,
            sticky="ew"
        )

        ctk.CTkButton(
            actions,
            text="- Diminuer",
            height=32,
            fg_color=RED,
            hover_color=DARK_BURGUNDY,
            font=("Arial", 10, "bold"),
            command=lambda p=product: self.open_operation_dialog(p, "OUT")
        ).grid(
            row=0,
            column=1,
            padx=4,
            pady=7,
            sticky="ew"
        )

    # -------------------------------------------------
    # FENÊTRE AUGMENTER / DIMINUER
    # -------------------------------------------------

    def open_operation_dialog(self, product, operation):

        is_entry = operation == "IN"
        available = product["quantity"] or 0

        dialog = ctk.CTkToplevel(self)

        dialog.title(
            "Augmenter le stock"
            if is_entry else "Diminuer le stock"
        )

        dialog.geometry("480x430")
        dialog.resizable(False, False)
        dialog.configure(fg_color=LIGHT_BG)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text=(
                "Augmenter le stock"
                if is_entry else "Diminuer le stock"
            ),
            font=("Arial", 24, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(pady=(25, 10))

        ctk.CTkLabel(
            dialog,
            text=product["name"],
            font=("Arial", 15, "bold"),
            text_color=BURGUNDY
        ).pack(pady=5)

        ctk.CTkLabel(
            dialog,
            text=(
                f"Code : {product['product_code']}\n"
                f"Quantité disponible : {available}"
            ),
            font=("Arial", 12),
            text_color=GREY
        ).pack(pady=5)

        ctk.CTkLabel(
            dialog,
            text=(
                "Quantité à ajouter :"
                if is_entry else "Quantité à retirer :"
            ),
            font=("Arial", 13, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(pady=(20, 5))

        quantity_entry = ctk.CTkEntry(
            dialog,
            width=250,
            height=42,
            placeholder_text="Saisir une quantité",
            fg_color=WHITE,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY
        )
        quantity_entry.pack()

        def confirm_operation():

            try:
                amount = int(quantity_entry.get().strip())

                if amount <= 0:
                    raise ValueError

            except ValueError:
                messagebox.showwarning(
                    "Quantité invalide",
                    "Saisissez un nombre entier supérieur à zéro.",
                    parent=dialog
                )
                return

            self.apply_stock_operation(
                product,
                operation,
                amount,
                dialog
            )

        ctk.CTkButton(
            dialog,
            text="Confirmer",
            width=220,
            height=43,
            fg_color=GREEN if is_entry else RED,
            hover_color=DARK_BURGUNDY,
            command=confirm_operation
        ).pack(pady=25)

        ctk.CTkButton(
            dialog,
            text="Annuler",
            width=150,
            height=35,
            fg_color="transparent",
            border_width=1,
            border_color=GREY,
            text_color=GREY,
            hover_color=LIGHT_ORANGE,
            command=dialog.destroy
        ).pack()

    # -------------------------------------------------
    # TRAITEMENT DE L'OPÉRATION
    # -------------------------------------------------

    def apply_stock_operation(self, product, operation, amount, dialog):

        conn = get_connection()

        if conn is None:
            messagebox.showerror(
                "Erreur",
                "Connexion à MySQL impossible.",
                parent=dialog
            )
            return

        cursor = None
        committed = False

        try:
            cursor = conn.cursor(dictionary=True)

            cursor.execute("""
                SELECT quantity, minimum_quantity
                FROM stock
                WHERE product_id = %s
                FOR UPDATE
            """, (product["id"],))

            data = cursor.fetchone()

            if data is None:
                raise Exception(
                    "Aucune ligne de stock pour ce produit."
                )

            old_quantity = data["quantity"]
            minimum = data["minimum_quantity"]

            old_status = self.get_status(
                old_quantity, minimum
            )[0]

            if operation == "IN":
                new_quantity = old_quantity + amount

            else:
                if amount > old_quantity:
                    messagebox.showwarning(
                        "Stock insuffisant",
                        f"Quantité disponible : {old_quantity}.",
                        parent=dialog
                    )

                    conn.rollback()
                    return

                new_quantity = old_quantity - amount

            cursor.execute("""
                UPDATE stock
                SET quantity = %s
                WHERE product_id = %s
            """, (new_quantity, product["id"]))

            new_status = self.get_status(
                new_quantity, minimum
            )[0]

            # Validation de la modification du stock
            conn.commit()
            committed = True

            # Enregistrement dans l'historique
            action = "STOCK_IN" if operation == "IN" else "STOCK_OUT"

            actor = None
            if self.user:
                actor = (
                    self.user.get("username")
                    or self.user.get("full_name")
                )

            operation_label = (
                "ajoutée" if operation == "IN"
                else "retirée"
            )

            details = (
                f"Produit : {product['name']} "
                f"({product['product_code']}) | "
                f"Ancienne quantité : {old_quantity} | "
                f"Quantité {operation_label} : {amount} | "
                f"Nouvelle quantité : {new_quantity}"
            )

            history_saved = record_history(
                action=action,
                actor=actor,
                details=details
            )

            if not history_saved:
                print("Attention : opération non enregistrée dans l'historique.")

            # Notifications si le statut change
            if old_status != new_status:

                try:
                    notify_stock_status_change(
                        product["product_code"],
                        old_status,
                        new_status
                    )

                except Exception as notification_error:
                    print(
                        "Erreur notification :",
                        notification_error
                    )

            messagebox.showinfo(
                "Opération réussie",
                f"Opération effectuée avec succès !\n\n"
                f"Ancienne quantité : {old_quantity}\n"
                f"Quantité ajoutée/retirée : {amount}\n"
                f"Nouvelle quantité : {new_quantity}",
                parent=dialog
            )

            dialog.destroy()

            self.load_stock()

            if self.on_data_changed:
                self.on_data_changed()

        except Exception as e:

            if not committed:
                conn.rollback()

            messagebox.showerror(
                "Erreur",
                f"Impossible de modifier le stock :\n{e}",
                parent=dialog
            )

        finally:

            if cursor:
                cursor.close()

            conn.close()
