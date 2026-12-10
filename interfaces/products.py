
import os
import sys
import customtkinter as ctk
from tkinter import messagebox

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from database.connection import get_connection

ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
LIGHT_ORANGE = "#FFF0E7"
GREY = "#806C6C"
GREEN = "#27865C"


class ProductsApp(ctk.CTkFrame):

    def __init__(self, parent, on_data_changed=None):
        super().__init__(parent, fg_color=LIGHT_BG)

        self.on_data_changed = on_data_changed
        self.products = []

        self.columns = [
            ("Produit", 3, 190),
            ("Code", 2, 140),
            ("Catégorie", 2, 130),
            ("Stock", 1, 75),
            ("Seuil min.", 1, 85),
            ("Actions", 3, 205)
        ]

        self.create_interface()
        self.load_products()

    # -------------------------------------------------
    # INTERFACE PRINCIPALE
    # -------------------------------------------------

    def create_interface(self):

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=35, pady=(30, 10))

        ctk.CTkLabel(
            header,
            text="Gestion des produits",
            font=("Arial", 28, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="+ Ajouter un produit",
            width=175,
            height=42,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            font=("Arial", 13, "bold"),
            command=self.open_add_dialog
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text="Consultez et gérez les produits de l'hôpital Plateau.",
            font=("Arial", 13),
            text_color=GREY
        ).pack(anchor="w", padx=37, pady=(0, 20))

        # Recherche
        search_frame = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        search_frame.pack(
            fill="x",
            padx=35,
            pady=(0, 15)
        )

        self.search_entry = ctk.CTkEntry(
            search_frame,
            height=42,
            width=350,
            placeholder_text="Rechercher par nom ou code...",
            fg_color=WHITE,
            border_color="#E9C9C2",
            text_color=DARK_BURGUNDY,
            font=("Arial", 13)
        )
        self.search_entry.pack(side="left")

        self.search_entry.bind(
            "<KeyRelease>",
            lambda event: self.display_products()
        )

        ctk.CTkButton(
            search_frame,
            text="Actualiser",
            height=42,
            width=110,
            fg_color=ORANGE,
            hover_color=BURGUNDY,
            text_color=DARK_BURGUNDY,
            command=self.load_products
        ).pack(side="right")

        # Nombre de produits
        self.count_label = ctk.CTkLabel(
            self,
            text="0 produit(s)",
            font=("Arial", 13, "bold"),
            text_color=BURGUNDY
        )
        self.count_label.pack(
            anchor="w",
            padx=38,
            pady=(0, 8)
        )

        # Conteneur du tableau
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

        self.products_frame = ctk.CTkScrollableFrame(
            self.table_container,
            fg_color=WHITE,
            corner_radius=10
        )
        self.products_frame.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=12
        )

        # IMPORTANT :
        # Toutes les cellules du tableau utilisent
        # le même parent et les mêmes colonnes.
        for col, (_, weight, min_width) in enumerate(self.columns):
            self.products_frame.grid_columnconfigure(
                col,
                weight=weight,
                minsize=min_width,
                uniform="products_table"
            )

    # -------------------------------------------------
    # CHARGEMENT DES PRODUITS
    # -------------------------------------------------

    def load_products(self):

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
                    p.description,
                    s.quantity,
                    s.minimum_quantity
                FROM products p
                LEFT JOIN stock s
                    ON p.id = s.product_id
                ORDER BY p.name
            """)

            self.products = cursor.fetchall()
            self.display_products()

        except Exception as e:
            messagebox.showerror(
                "Erreur",
                f"Impossible de charger les produits :\n{e}",
                parent=self
            )

        finally:
            if cursor:
                cursor.close()

            conn.close()

    # -------------------------------------------------
    # AFFICHAGE DU TABLEAU
    # -------------------------------------------------

    def display_products(self):

        for widget in self.products_frame.winfo_children():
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

        # En-tête
        for col, (title, _, _) in enumerate(self.columns):

            ctk.CTkLabel(
                self.products_frame,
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
                self.products_frame,
                text="Aucun produit trouvé.",
                font=("Arial", 14),
                text_color=GREY
            ).grid(
                row=1,
                column=0,
                columnspan=6,
                pady=35
            )

            return

        for index, product in enumerate(filtered, start=1):
            self.create_product_row(product, index)

    # -------------------------------------------------
    # UNE LIGNE DU TABLEAU
    # -------------------------------------------------

    def create_product_row(self, product, row_index):

        quantity = product["quantity"] or 0
        minimum = product["minimum_quantity"] or 0

        if quantity == 0:
            stock_color = RED
        elif quantity <= minimum:
            stock_color = ORANGE
        else:
            stock_color = GREEN

        values = [
            product["name"] or "-",
            product["product_code"] or "-",
            product["category"] or "-",
            str(quantity),
            str(minimum)
        ]

        for col, value in enumerate(values):

            ctk.CTkLabel(
                self.products_frame,
                text=value,
                font=("Arial", 11),
                text_color=(
                    stock_color if col == 3
                    else DARK_BURGUNDY
                ),
                fg_color="#FFFCFA",
                corner_radius=6,
                anchor="w" if col < 3 else "center",
                wraplength=170
            ).grid(
                row=row_index,
                column=col,
                sticky="nsew",
                padx=4,
                pady=4,
                ipady=12
            )

        # Boutons d'action
        actions = ctk.CTkFrame(
            self.products_frame,
            fg_color="#FFFCFA",
            corner_radius=6
        )

        actions.grid(
            row=row_index,
            column=5,
            sticky="nsew",
            padx=4,
            pady=4
        )

        actions.grid_columnconfigure(0, weight=1)
        actions.grid_columnconfigure(1, weight=1)

        ctk.CTkButton(
            actions,
            text="Modifier",
            height=32,
            fg_color=ORANGE,
            hover_color=BURGUNDY,
            text_color=DARK_BURGUNDY,
            font=("Arial", 10, "bold"),
            command=lambda p=product: self.open_edit_dialog(p)
        ).grid(
            row=0,
            column=0,
            padx=4,
            pady=7,
            sticky="ew"
        )

        ctk.CTkButton(
            actions,
            text="Supprimer",
            height=32,
            fg_color=RED,
            hover_color=DARK_BURGUNDY,
            text_color=WHITE,
            font=("Arial", 10, "bold"),
            command=lambda p=product: self.delete_product(p)
        ).grid(
            row=0,
            column=1,
            padx=4,
            pady=7,
            sticky="ew"
        )

    # -------------------------------------------------
    # AJOUTER / MODIFIER
    # -------------------------------------------------

    def open_add_dialog(self):
        self.open_product_dialog()

    def open_edit_dialog(self, product):
        self.open_product_dialog(product)

    def open_product_dialog(self, product=None):

        editing = product is not None

        dialog = ctk.CTkToplevel(self)

        dialog.title(
            "Modifier un produit"
            if editing else "Ajouter un produit"
        )

        dialog.geometry("520x650")
        dialog.resizable(False, False)
        dialog.configure(fg_color=LIGHT_BG)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text=(
                "Modifier le produit"
                if editing else "Nouveau produit"
            ),
            font=("Arial", 24, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(pady=(25, 20))

        fields = {}

        field_data = [
            ("Code produit", "product_code"),
            ("Nom du produit", "name"),
            ("Catégorie", "category"),
            ("Description", "description"),
            ("Quantité en stock", "quantity"),
            ("Seuil minimum", "minimum_quantity")
        ]

        for label_text, field_name in field_data:

            ctk.CTkLabel(
                dialog,
                text=label_text,
                font=("Arial", 12, "bold"),
                text_color=DARK_BURGUNDY
            ).pack(
                anchor="w",
                padx=45,
                pady=(5, 2)
            )

            entry = ctk.CTkEntry(
                dialog,
                width=430,
                height=38,
                fg_color=WHITE,
                border_color="#E9C9C2",
                text_color=DARK_BURGUNDY,
                placeholder_text=label_text
            )

            entry.pack(
                padx=35,
                pady=(0, 5)
            )

            fields[field_name] = entry

            if editing:
                value = product.get(field_name)

                if value is not None:
                    entry.insert(0, str(value))

        if editing:
            fields["product_code"].configure(
                state="disabled"
            )

        def save_product():

            code = fields["product_code"].get().strip().upper()
            name = fields["name"].get().strip()
            category = fields["category"].get().strip()
            description = fields["description"].get().strip()

            try:
                quantity_text = fields["quantity"].get().strip()
                minimum_text = fields["minimum_quantity"].get().strip()

                quantity = int(quantity_text)
                minimum = int(minimum_text)

                if quantity < 0 or minimum < 0:
                    raise ValueError

            except ValueError:

                messagebox.showwarning(
                    "Valeurs invalides",
                    "La quantité et le seuil doivent être des nombres entiers positifs ou nuls.",
                    parent=dialog
                )
                return

            if not code or not name or not category:

                messagebox.showwarning(
                    "Champs obligatoires",
                    "Veuillez remplir le code, le nom et la catégorie.",
                    parent=dialog
                )
                return

            conn = get_connection()

            if conn is None:
                messagebox.showerror(
                    "Erreur",
                    "Connexion à MySQL impossible.",
                    parent=dialog
                )
                return

            cursor = None

            try:
                cursor = conn.cursor()

                if editing:

                    cursor.execute("""
                        UPDATE products
                        SET name=%s,
                            category=%s,
                            description=%s
                        WHERE id=%s
                    """, (
                        name,
                        category,
                        description,
                        product["id"]
                    ))

                    cursor.execute("""
                        UPDATE stock
                        SET quantity=%s,
                            minimum_quantity=%s
                        WHERE product_id=%s
                    """, (
                        quantity,
                        minimum,
                        product["id"]
                    ))

                else:

                    cursor.execute("""
                        INSERT INTO products
                        (
                            product_code,
                            name,
                            category,
                            description
                        )
                        VALUES (%s, %s, %s, %s)
                    """, (
                        code,
                        name,
                        category,
                        description
                    ))

                    product_id = cursor.lastrowid

                    cursor.execute("""
                        INSERT INTO stock
                        (
                            product_id,
                            quantity,
                            minimum_quantity
                        )
                        VALUES (%s, %s, %s)
                    """, (
                        product_id,
                        quantity,
                        minimum
                    ))

                conn.commit()

                messagebox.showinfo(
                    "Succès",
                    (
                        "Produit modifié avec succès !"
                        if editing
                        else "Produit ajouté avec succès !"
                    ),
                    parent=dialog
                )

                dialog.destroy()
                self.load_products()

                if self.on_data_changed:
                    self.on_data_changed()

            except Exception as e:

                conn.rollback()

                messagebox.showerror(
                    "Erreur",
                    f"Impossible d'enregistrer le produit :\n{e}",
                    parent=dialog
                )

            finally:
                if cursor:
                    cursor.close()

                conn.close()

        ctk.CTkButton(
            dialog,
            text="Enregistrer",
            height=45,
            width=220,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            font=("Arial", 14, "bold"),
            command=save_product
        ).pack(pady=20)

    # -------------------------------------------------
    # SUPPRIMER UN PRODUIT
    # -------------------------------------------------

    def delete_product(self, product):

        confirm = messagebox.askyesno(
            "Confirmation",
            f"Voulez-vous vraiment supprimer :\n\n{product['name']} ?",
            parent=self
        )

        if not confirm:
            return

        conn = get_connection()

        if conn is None:
            messagebox.showerror(
                "Erreur",
                "Connexion à MySQL impossible.",
                parent=self
            )
            return

        cursor = None

        try:
            cursor = conn.cursor()

            cursor.execute(
                "DELETE FROM stock WHERE product_id=%s",
                (product["id"],)
            )

            cursor.execute(
                "DELETE FROM products WHERE id=%s",
                (product["id"],)
            )

            conn.commit()

            messagebox.showinfo(
                "Succès",
                "Produit supprimé avec succès !",
                parent=self
            )

            self.load_products()

            if self.on_data_changed:
                self.on_data_changed()

        except Exception as e:

            conn.rollback()

            messagebox.showerror(
                "Suppression impossible",
                f"Le produit n'a pas pu être supprimé.\n\n{e}",
                parent=self
            )

        finally:
            if cursor:
                cursor.close()

            conn.close()
