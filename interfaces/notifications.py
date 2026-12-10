
import customtkinter as ctk
from tkinter import messagebox
from datetime import datetime

from database.notifications import (
    get_notifications,
    mark_notification_read,
    count_unread_notifications
)


# ---------------- COULEURS ----------------

DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
ORANGE = "#FF9C54"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
LIGHT_ORANGE = "#FFF0E7"
GREY = "#806C6C"
GREEN = "#27865C"


class NotificationsApp(ctk.CTkFrame):

    def __init__(self, parent, user, on_data_changed=None):
        super().__init__(parent, fg_color=LIGHT_BG)

        self.user = user
        self.on_data_changed = on_data_changed

        self.user_id = self.get_user_id()

        self.create_interface()
        self.refresh_notifications()

    # ---------------- UTILISATEUR ----------------

    def get_user_id(self):
        if isinstance(self.user, dict):
            return self.user.get("id")

        return getattr(self.user, "id", None)

    # ---------------- INTERFACE ----------------

    def create_interface(self):

        header = ctk.CTkFrame(
            self,
            fg_color="transparent"
        )
        header.pack(fill="x", padx=30, pady=(25, 10))

        ctk.CTkLabel(
            header,
            text="Notifications",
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
            command=self.refresh_notifications
        ).pack(side="right")

        self.counter_label = ctk.CTkLabel(
            self,
            text="",
            font=("Arial", 13, "bold"),
            text_color=GREY
        )
        self.counter_label.pack(
            anchor="w",
            padx=35,
            pady=(0, 15)
        )

        self.notifications_frame = ctk.CTkScrollableFrame(
            self,
            fg_color=LIGHT_BG,
            corner_radius=10
        )
        self.notifications_frame.pack(
            fill="both",
            expand=True,
            padx=25,
            pady=(0, 20)
        )

    # ---------------- ACTUALISATION ----------------

    def refresh_notifications(self):

        for widget in self.notifications_frame.winfo_children():
            widget.destroy()

        if not self.user_id:
            self.counter_label.configure(
                text="Utilisateur non identifié."
            )
            self.show_empty_message(
                "Impossible d'identifier l'utilisateur connecté."
            )
            self.notify_parent()
            return

        notifications = get_notifications(self.user_id)
        unread = count_unread_notifications(self.user_id)

        self.counter_label.configure(
            text=f"{unread} notification(s) non lue(s)"
        )

        if not notifications:
            self.show_empty_message(
                "Vous n'avez aucune notification pour le moment."
            )
            self.notify_parent()
            return

        for notification in notifications:
            self.create_notification_card(notification)

        self.notify_parent()

    def show_empty_message(self, message):

        ctk.CTkLabel(
            self.notifications_frame,
            text=message,
            font=("Arial", 14),
            text_color=GREY
        ).pack(pady=50)

    # ---------------- CLASSIFICATION ----------------

    def classify_notification(self, message):

        lower_message = message.lower()

        if (
            "rupture de stock" in lower_message
            or "out_of_stock" in lower_message
        ):
            return "✕", RED, "Rupture de stock"

        if (
            "stock faible" in lower_message
            or "low_stock" in lower_message
        ):
            return "!", ORANGE, "Stock faible"

        if (
            "nouvelle demande" in lower_message
            or "demande reçue" in lower_message
            or "demande recue" in lower_message
        ):
            return "↗", ORANGE, "Nouvelle demande de transfert"

        if (
            "acceptée" in lower_message
            or "acceptee" in lower_message
            or "accepted" in lower_message
        ):
            return "✓", GREEN, "Demande acceptée"

        if (
            "refusée" in lower_message
            or "refusee" in lower_message
            or "rejected" in lower_message
        ):
            return "✕", RED, "Demande refusée"

        if (
            "réception confirmée" in lower_message
            or "reception confirmee" in lower_message
            or "completed" in lower_message
        ):
            return "✓", GREEN, "Réception confirmée"

        if (
            "échec" in lower_message
            or "echec" in lower_message
            or "failed" in lower_message
        ):
            return "!", RED, "Échec du transfert"

        return "●", BURGUNDY, "Notification"

    # ---------------- CARTE NOTIFICATION ----------------

    def create_notification_card(self, notification):

        is_read = bool(notification.get("is_read", 0))

        card = ctk.CTkFrame(
            self.notifications_frame,
            fg_color=WHITE if is_read else LIGHT_ORANGE,
            corner_radius=12,
            border_width=1,
            border_color="#F0D6CF"
        )
        card.pack(fill="x", padx=5, pady=7)

        content = ctk.CTkFrame(
            card,
            fg_color="transparent"
        )
        content.pack(
            fill="x",
            padx=18,
            pady=14
        )

        message = notification.get("message", "")
        icon, color, title = self.classify_notification(message)

        top = ctk.CTkFrame(
            content,
            fg_color="transparent"
        )
        top.pack(fill="x")

        ctk.CTkLabel(
            top,
            text=f"{icon}  {title}",
            font=("Arial", 14, "bold"),
            text_color=color
        ).pack(side="left")

        if not is_read:
            ctk.CTkLabel(
                top,
                text="NON LUE",
                font=("Arial", 10, "bold"),
                text_color=WHITE,
                fg_color=BURGUNDY,
                corner_radius=6
            ).pack(side="right", padx=5)

        ctk.CTkLabel(
            content,
            text=message,
            font=("Arial", 12),
            text_color=DARK_BURGUNDY,
            wraplength=850,
            justify="left"
        ).pack(anchor="w", pady=(10, 5))

        request_code = notification.get("request_code")

        if request_code:
            ctk.CTkLabel(
                content,
                text=f"Référence de demande : {request_code}",
                font=("Arial", 10, "bold"),
                text_color=GREY
            ).pack(anchor="w", pady=(0, 6))

        created_at = notification.get("created_at")
        date_text = self.format_date(created_at)

        bottom = ctk.CTkFrame(
            content,
            fg_color="transparent"
        )
        bottom.pack(fill="x")

        ctk.CTkLabel(
            bottom,
            text=date_text,
            font=("Arial", 10),
            text_color=GREY
        ).pack(side="left")

        if not is_read:
            ctk.CTkButton(
                bottom,
                text="Marquer comme lue",
                width=145,
                height=30,
                corner_radius=8,
                fg_color=BURGUNDY,
                hover_color=DARK_BURGUNDY,
                font=("Arial", 11, "bold"),
                command=lambda n=notification:
                    self.mark_as_read(n["id"])
            ).pack(side="right")

        else:
            ctk.CTkLabel(
                bottom,
                text="✓ Lue",
                font=("Arial", 11, "bold"),
                text_color=GREEN
            ).pack(side="right")

    # ---------------- FORMAT DATE ----------------

    def format_date(self, created_at):

        if isinstance(created_at, datetime):
            return created_at.strftime("%d/%m/%Y à %H:%M")

        if created_at:
            return str(created_at)

        return "Date inconnue"

    # ---------------- MARQUER COMME LUE ----------------

    def mark_as_read(self, notification_id):

        success = mark_notification_read(
            notification_id,
            self.user_id
        )

        if success:
            self.refresh_notifications()
        else:
            messagebox.showerror(
                "Erreur",
                "Impossible de marquer cette notification comme lue.",
                parent=self
            )

    # ---------------- MISE À JOUR DU DASHBOARD ----------------

    def notify_parent(self):

        if self.on_data_changed:
            self.on_data_changed()
