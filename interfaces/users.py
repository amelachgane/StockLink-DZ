
import customtkinter as ctk
from tkinter import messagebox

from database.users import (
    get_all_users,
    add_user,
    update_user,
    delete_user
)


# ---------------- COULEURS ----------------

ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
LIGHT_ORANGE = "#FFF0E7"
GREY = "#806C6C"
GREEN = "#27865C"


class UsersApp(ctk.CTkFrame):

    def __init__(self, parent, user, on_data_changed=None):
        super().__init__(parent, fg_color=LIGHT_BG)

        self.user = user
        self.on_data_changed = on_data_changed

        self.create_interface()
        self.refresh_users()

    # ---------------- INTERFACE ----------------

    def create_interface(self):

        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=35, pady=(30, 10))

        ctk.CTkLabel(
            header,
            text="Gestion des utilisateurs",
            font=("Arial", 28, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="+ Ajouter un utilisateur",
            width=190,
            height=40,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=self.open_add_dialog
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text="Gérez les comptes et consultez les adresses e-mail des utilisateurs.",
            font=("Arial", 13),
            text_color=GREY
        ).pack(anchor="w", padx=38, pady=(0, 20))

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
            padx=25,
            pady=(0, 25)
        )

        self.table = ctk.CTkScrollableFrame(
            self.table_container,
            fg_color=WHITE
        )
        self.table.pack(
            fill="both",
            expand=True,
            padx=10,
            pady=12
        )

    # ---------------- TABLEAU ----------------

    def refresh_users(self):

        for widget in self.table.winfo_children():
            widget.destroy()

        columns = [
            ("ID", 1),
            ("Nom complet", 2),
            ("Identifiant", 2),
            ("E-mail", 3),
            ("Statut", 2),
            ("Rôle", 1),
            ("Actions", 3)
        ]

        for col, (_, weight) in enumerate(columns):
            self.table.grid_columnconfigure(
                col,
                weight=weight,
                uniform="users_table"
            )

        for col, (title, _) in enumerate(columns):
            ctk.CTkLabel(
                self.table,
                text=title,
                font=("Arial", 11, "bold"),
                text_color=DARK_BURGUNDY,
                fg_color=LIGHT_ORANGE,
                corner_radius=7
            ).grid(
                row=0,
                column=col,
                sticky="nsew",
                padx=3,
                pady=(0, 8),
                ipady=12
            )

        users = get_all_users()

        if not users:
            ctk.CTkLabel(
                self.table,
                text="Aucun utilisateur trouvé.",
                font=("Arial", 14),
                text_color=GREY
            ).grid(
                row=1,
                column=0,
                columnspan=7,
                pady=35
            )
            return

        for row_index, item in enumerate(users, start=1):

            email = item.get("email") or "Non renseigné"
            verified = bool(item.get("email_verified"))

            values = [
                str(item["id"]),
                item["full_name"],
                item["username"],
                email,
                "Vérifié" if verified else "Non vérifié",
                item["role"].upper()
            ]

            for col, value in enumerate(values):

                if col == 4:
                    text_color = GREEN if verified else RED
                elif col == 5:
                    text_color = ORANGE if item["role"] == "admin" else GREEN
                else:
                    text_color = DARK_BURGUNDY

                ctk.CTkLabel(
                    self.table,
                    text=value,
                    font=("Arial", 10),
                    text_color=text_color,
                    fg_color="#FFFCFA",
                    corner_radius=6,
                    anchor="center" if col in (0, 4, 5) else "w"
                ).grid(
                    row=row_index,
                    column=col,
                    sticky="nsew",
                    padx=3,
                    pady=4,
                    ipady=12
                )

            actions = ctk.CTkFrame(
                self.table,
                fg_color="transparent"
            )
            actions.grid(
                row=row_index,
                column=6,
                padx=3,
                pady=4,
                sticky="nsew"
            )

            ctk.CTkButton(
                actions,
                text="Modifier",
                width=75,
                height=30,
                fg_color=ORANGE,
                hover_color="#E9873E",
                text_color=DARK_BURGUNDY,
                command=lambda u=item: self.open_edit_dialog(u)
            ).pack(side="left", padx=2)

            ctk.CTkButton(
                actions,
                text="Supprimer",
                width=75,
                height=30,
                fg_color=RED,
                hover_color=BURGUNDY,
                command=lambda u=item: self.confirm_delete(u)
            ).pack(side="left", padx=2)

    # ---------------- FENETRE UTILISATEUR ----------------

    def open_user_dialog(self, mode, selected_user=None):

        is_edit = mode == "edit"

        dialog = ctk.CTkToplevel(self)
        dialog.title(
            "Modifier un utilisateur" if is_edit
            else "Ajouter un utilisateur"
        )
        dialog.geometry("430x550" if not is_edit else "430x590")
        dialog.resizable(False, False)
        dialog.configure(fg_color=LIGHT_BG)
        dialog.transient(self.winfo_toplevel())
        dialog.grab_set()

        ctk.CTkLabel(
            dialog,
            text="Modifier le compte" if is_edit else "Nouveau compte",
            font=("Arial", 23, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(pady=(25, 20))

        form = ctk.CTkFrame(dialog, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=35)

        ctk.CTkLabel(
            form,
            text="Nom complet",
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", pady=(5, 5))

        full_name_entry = ctk.CTkEntry(
            form,
            height=40,
            placeholder_text="Nom complet"
        )
        full_name_entry.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            form,
            text="Identifiant",
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", pady=(5, 5))

        username_entry = ctk.CTkEntry(
            form,
            height=40,
            placeholder_text="Identifiant"
        )
        username_entry.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            form,
            text="Mot de passe" if not is_edit
            else "Nouveau mot de passe (facultatif)",
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", pady=(5, 5))

        password_entry = ctk.CTkEntry(
            form,
            height=40,
            show="*",
            placeholder_text="Mot de passe"
        )
        password_entry.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            form,
            text="Rôle",
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", pady=(5, 5))

        role_menu = ctk.CTkOptionMenu(
            form,
            values=["agent", "admin"],
            height=40,
            fg_color=BURGUNDY,
            button_color=DARK_BURGUNDY,
            button_hover_color=RED
        )
        role_menu.pack(fill="x", pady=(0, 20))

        if is_edit:
            full_name_entry.insert(0, selected_user["full_name"])
            username_entry.insert(0, selected_user["username"])
            role_menu.set(selected_user["role"])

        def save_user():

            full_name = full_name_entry.get().strip()
            username = username_entry.get().strip()
            password = password_entry.get()
            role = role_menu.get()

            if not full_name or not username:
                messagebox.showwarning(
                    "Champs obligatoires",
                    "Veuillez remplir le nom complet et l'identifiant.",
                    parent=dialog
                )
                return

            if not is_edit and not password:
                messagebox.showwarning(
                    "Mot de passe obligatoire",
                    "Veuillez saisir un mot de passe.",
                    parent=dialog
                )
                return

            if password and len(password) < 8:
                messagebox.showwarning(
                    "Mot de passe invalide",
                    "Le mot de passe doit contenir au moins 8 caractères.",
                    parent=dialog
                )
                return

            if is_edit:
                success, message = update_user(
                    selected_user["id"],
                    username,
                    full_name,
                    role,
                    password if password else None
                )
            else:
                success, message = add_user(
                    username,
                    full_name,
                    password,
                    role
                )

            if success:
                messagebox.showinfo(
                    "Succès",
                    message,
                    parent=dialog
                )
                dialog.destroy()
                self.refresh_users()

                if self.on_data_changed:
                    self.on_data_changed()
            else:
                messagebox.showerror(
                    "Erreur",
                    message,
                    parent=dialog
                )

        ctk.CTkButton(
            form,
            text="Enregistrer",
            height=42,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=save_user
        ).pack(fill="x", pady=(5, 10))

        ctk.CTkButton(
            form,
            text="Annuler",
            height=38,
            fg_color="transparent",
            border_width=1,
            border_color=BURGUNDY,
            text_color=BURGUNDY,
            hover_color=LIGHT_ORANGE,
            command=dialog.destroy
        ).pack(fill="x")

    def open_add_dialog(self):
        self.open_user_dialog("add")

    def open_edit_dialog(self, selected_user):
        self.open_user_dialog("edit", selected_user)

    # ---------------- SUPPRESSION ----------------

    def confirm_delete(self, selected_user):

        if selected_user["id"] == self.user["id"]:
            messagebox.showwarning(
                "Action impossible",
                "Vous ne pouvez pas supprimer votre propre compte.",
                parent=self
            )
            return

        confirmed = messagebox.askyesno(
            "Confirmation",
            f"Voulez-vous vraiment supprimer le compte "
            f"{selected_user['username']} ?",
            parent=self
        )

        if not confirmed:
            return

        success, message = delete_user(selected_user["id"])

        if success:
            messagebox.showinfo(
                "Succès",
                message,
                parent=self
            )
            self.refresh_users()

            if self.on_data_changed:
                self.on_data_changed()
        else:
            messagebox.showerror(
                "Erreur",
                message,
                parent=self
            )
