import os
import sys
from datetime import datetime

import customtkinter as ctk
from tkinter import messagebox

# --------------------------------------------------
# CHEMINS ET IMPORTS CORBA
# --------------------------------------------------

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IDL_DIR = os.path.join(BASE_DIR, "idl")

if IDL_DIR not in sys.path:
    sys.path.insert(0, IDL_DIR)
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from omniORB import CORBA
import StockLink_idl
import StockLink


# --------------------------------------------------
# COULEURS
# --------------------------------------------------

ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
LIGHT_ORANGE = "#FFF0E7"
GREY = "#806C6C"
GREEN = "#27865C"


class ReceivedRequestsApp(ctk.CTkFrame):
    """
    Page Plateau des demandes reçues de USTO.

    L'acceptation vérifie la disponibilité sans retirer le stock.
    Le retrait est effectué par markTransferCompleted() uniquement
    lorsque USTO confirme la réception physique.
    """

    LOCAL_HOSPITAL = "PLATEAU"
    IOR_FILE = os.path.join(BASE_DIR, "server_plateau.ior")

    def __init__(self, parent, user, **kwargs):
        super().__init__(parent, fg_color=LIGHT_BG, **kwargs)

        self.user = user
        self.orb = None
        self.partner = None
        self.requests = []

        self.create_interface()
        self.connect_and_load()

    # --------------------------------------------------
    # INTERFACE
    # --------------------------------------------------

    def create_interface(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=30, pady=(25, 8))

        ctk.CTkLabel(
            header,
            text="Demandes reçues",
            font=("Arial", 27, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="↻ Actualiser",
            width=120,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=self.connect_and_load
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text=(
                "Consultez et traitez les demandes de transfert "
                "envoyées par les hôpitaux partenaires."
            ),
            font=("Arial", 13),
            text_color=GREY
        ).pack(anchor="w", padx=33, pady=(0, 8))

        self.connection_label = ctk.CTkLabel(
            self,
            text="● Connexion au serveur Plateau...",
            font=("Arial", 12, "bold"),
            text_color=ORANGE
        )
        self.connection_label.pack(anchor="w", padx=33, pady=(0, 10))

        self.summary_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.summary_frame.pack(fill="x", padx=25)

        self.pending_label = self.create_stat("En attente", "0", ORANGE, 0)
        self.accepted_label = self.create_stat("Acceptées", "0", GREEN, 1)
        self.rejected_label = self.create_stat("Refusées", "0", RED, 2)

        container = ctk.CTkFrame(
            self,
            fg_color=WHITE,
            corner_radius=14,
            border_width=1,
            border_color="#F0D6CF"
        )
        container.pack(fill="both", expand=True, padx=30, pady=20)

        self.table = ctk.CTkScrollableFrame(container, fg_color=WHITE)
        self.table.pack(fill="both", expand=True, padx=12, pady=12)

    # --------------------------------------------------
    # STATISTIQUES
    # --------------------------------------------------

    def create_stat(self, title, value, color, column):
        card = ctk.CTkFrame(
            self.summary_frame,
            fg_color=WHITE,
            corner_radius=12,
            border_width=1,
            border_color="#F0D6CF"
        )
        card.grid(row=0, column=column, padx=10, pady=5, sticky="nsew")
        self.summary_frame.grid_columnconfigure(column, weight=1)

        ctk.CTkLabel(
            card,
            text=title,
            font=("Arial", 12),
            text_color=GREY
        ).pack(pady=(12, 3))

        label = ctk.CTkLabel(
            card,
            text=value,
            font=("Arial", 25, "bold"),
            text_color=color
        )
        label.pack(pady=(0, 12))
        return label

    # --------------------------------------------------
    # CONNEXION AU SERVEUR CORBA PLATEAU
    # --------------------------------------------------

    def connect_to_server(self):
        if not os.path.isfile(self.IOR_FILE):
            raise FileNotFoundError(
                "Fichier IOR du serveur Plateau introuvable :\n"
                f"{self.IOR_FILE}\n\n"
                "Démarrez server_plateau.py et vérifiez que "
                "server_plateau.ior est créé à la racine du projet."
            )

        with open(self.IOR_FILE, "r", encoding="utf-8") as file:
            ior = file.read().strip()

        if not ior:
            raise RuntimeError("Le fichier server_plateau.ior est vide.")

        if self.orb is None:
            self.orb = CORBA.ORB_init([], CORBA.ORB_ID)

        obj = self.orb.string_to_object(ior)
        self.partner = obj._narrow(StockLink.StockService)

        if self.partner is None:
            raise RuntimeError(
                "Impossible de se connecter à StockLink.StockService."
            )

        response = self.partner.ping()
        print("[CORBA PLATEAU] Ping :", response)

    # --------------------------------------------------
    # CHARGEMENT DES DEMANDES
    # --------------------------------------------------

    def connect_and_load(self):
        self.connection_label.configure(
            text="● Connexion au serveur Plateau...",
            text_color=ORANGE
        )

        try:
            self.connect_to_server()
            self.load_requests()

            self.connection_label.configure(
                text="● Serveur CORBA Plateau connecté",
                text_color=GREEN
            )

        except Exception as exc:
            self.partner = None
            self.requests = []
            self.update_statistics()
            self.display_requests()

            self.connection_label.configure(
                text="● Serveur CORBA Plateau indisponible",
                text_color=RED
            )
            print("[CORBA] Erreur page Demandes reçues :", repr(exc))

            messagebox.showerror(
                "Connexion CORBA",
                f"Impossible de charger les demandes :\n\n{exc}",
                parent=self
            )

    def load_requests(self):
        if self.partner is None:
            raise RuntimeError("Le serveur CORBA Plateau n'est pas connecté.")

        # Le serveur filtre les demandes destinées à PLATEAU.
        remote_requests = self.partner.getIncomingRequests(self.LOCAL_HOSPITAL)

        self.requests = []
        for request in remote_requests:
            self.requests.append({
                "request_code": str(request.request_code),
                "sender_hospital_code": str(request.sender_hospital_code),
                "receiver_hospital_code": str(request.receiver_hospital_code),
                "product_code": str(request.product_code),
                "product_name": str(request.product_name),
                "quantity": int(request.quantity),
                "status": str(request.status),
                "created_at": str(request.created_at)
            })

        self.update_statistics()
        self.display_requests()

    # --------------------------------------------------
    # STATISTIQUES
    # --------------------------------------------------

    def update_statistics(self):
        pending = sum(r["status"] == "PENDING" for r in self.requests)
        accepted = sum(r["status"] in ("ACCEPTED", "COMPLETED") for r in self.requests)
        rejected = sum(r["status"] == "REJECTED" for r in self.requests)

        self.pending_label.configure(text=str(pending))
        self.accepted_label.configure(text=str(accepted))
        self.rejected_label.configure(text=str(rejected))

    # --------------------------------------------------
    # AFFICHAGE
    # --------------------------------------------------

    def display_requests(self):
        for widget in self.table.winfo_children():
            widget.destroy()

        headers = [
            "Date", "Hôpital demandeur", "Produit",
            "Code", "Quantité", "Statut", "Actions"
        ]
        weights = [2, 2, 3, 1, 1, 1, 2]

        for col, weight in enumerate(weights):
            self.table.grid_columnconfigure(
                col, weight=weight, uniform="request_table"
            )

        for col, title in enumerate(headers):
            ctk.CTkLabel(
                self.table,
                text=title,
                font=("Arial", 11, "bold"),
                text_color=DARK_BURGUNDY,
                fg_color=LIGHT_ORANGE,
                corner_radius=7
            ).grid(
                row=0, column=col, sticky="nsew",
                padx=3, pady=(5, 8), ipady=10
            )

        if not self.requests:
            ctk.CTkLabel(
                self.table,
                text=(
                    "Aucune demande reçue pour le moment.\n"
                    "Les demandes envoyées par USTO apparaîtront ici."
                ),
                font=("Arial", 14),
                text_color=GREY,
                justify="center"
            ).grid(row=1, column=0, columnspan=7, pady=50)
            return

        status_colors = {
            "PENDING": ORANGE,
            "ACCEPTED": GREEN,
            "COMPLETED": GREEN,
            "REJECTED": RED,
            "FAILED": RED
        }

        for row, request in enumerate(self.requests, start=1):
            date_text = self.format_date(request["created_at"])
            status = request["status"]

            status_labels = {
                "PENDING": "En attente",
                "ACCEPTED": "Acceptée - en attente de réception",
                "COMPLETED": "Réception confirmée - stock retiré",
                "REJECTED": "Refusée",
                "FAILED": "Échec"
            }
            values = [
                date_text,
                request["sender_hospital_code"],
                request["product_name"],
                request["product_code"],
                str(request["quantity"]),
                status_labels.get(status, status)
            ]

            for col, value in enumerate(values):
                ctk.CTkLabel(
                    self.table,
                    text=value,
                    font=("Arial", 11),
                    text_color=(
                        status_colors.get(status, GREY)
                        if col == 5 else DARK_BURGUNDY
                    ),
                    fg_color="#FFFCFA",
                    corner_radius=6,
                    wraplength=150
                ).grid(
                    row=row, column=col, sticky="nsew",
                    padx=3, pady=4, ipady=10
                )

            actions = ctk.CTkFrame(self.table, fg_color="transparent")
            actions.grid(row=row, column=6, padx=3, pady=4)

            if status == "PENDING":
                ctk.CTkButton(
                    actions,
                    text="Accepter",
                    width=82,
                    height=29,
                    fg_color=GREEN,
                    hover_color="#1E6847",
                    command=lambda r=request: self.accept_request(r)
                ).pack(pady=2)

                ctk.CTkButton(
                    actions,
                    text="Refuser",
                    width=82,
                    height=29,
                    fg_color=RED,
                    hover_color="#A92F35",
                    command=lambda r=request: self.reject_request(r)
                ).pack(pady=2)
            else:
                ctk.CTkLabel(
                    actions,
                    text="Traitée",
                    text_color=GREY
                ).pack(pady=5)

    @staticmethod
    def format_date(value):
        if not value:
            return "-"
        try:
            parsed = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
            return parsed.strftime("%d/%m/%Y %H:%M")
        except (TypeError, ValueError):
            return value

    # --------------------------------------------------
    # IDENTITE DE L'UTILISATEUR
    # --------------------------------------------------

    def get_actor(self):
        if isinstance(self.user, dict):
            for key in ("username", "name", "email", "user_name"):
                if self.user.get(key):
                    return str(self.user[key])
        return "PLATEAU_USER"

    # --------------------------------------------------
    # ACCEPTER UNE DEMANDE
    # --------------------------------------------------

    def accept_request(self, request):
        if self.partner is None:
            messagebox.showerror(
                "Connexion",
                "Le serveur Plateau n'est pas connecté.",
                parent=self
            )
            return

        confirm = messagebox.askyesno(
            "Confirmer l'acceptation",
            (
                f"Accepter la demande de {request['sender_hospital_code']} ?\n\n"
                f"Produit : {request['product_name']}\n"
                f"Quantité : {request['quantity']}\n\n"
                "Le stock sera vérifié maintenant, mais il ne sera PAS retiré "
                "à cette étape. Il sera retiré uniquement lorsque USTO "
                "confirmera la réception physique."
            ),
            parent=self
        )
        if not confirm:
            return

        try:
            success = self.partner.acceptTransferRequest(
                request["request_code"],
                self.get_actor()
            )

            if success:
                messagebox.showinfo(
                    "Demande acceptée",
                    "La demande a été acceptée. Le stock Plateau n'a pas encore "
                    "été modifié. Il sera décrémenté lorsque USTO confirmera "
                    "la réception physique.",
                    parent=self
                )
            else:
                messagebox.showerror(
                    "Acceptation impossible",
                    "Le serveur a refusé la demande. Vérifiez le stock "
                    "disponible et le statut de la demande.",
                    parent=self
                )

            self.load_requests()

        except Exception as exc:
            print("[CORBA] Erreur acceptation :", repr(exc))
            messagebox.showerror(
                "Erreur CORBA",
                f"Impossible d'accepter la demande :\n{exc}",
                parent=self
            )

    # --------------------------------------------------
    # REFUSER UNE DEMANDE
    # --------------------------------------------------

    def reject_request(self, request):
        if self.partner is None:
            messagebox.showerror(
                "Connexion",
                "Le serveur Plateau n'est pas connecté.",
                parent=self
            )
            return

        confirm = messagebox.askyesno(
            "Confirmer le refus",
            (
                f"Refuser la demande de {request['sender_hospital_code']} ?\n\n"
                f"Produit : {request['product_name']}\n"
                f"Quantité : {request['quantity']}\n\n"
                "Aucun stock ne sera retiré."
            ),
            parent=self
        )
        if not confirm:
            return

        try:
            success = self.partner.rejectTransferRequest(
                request["request_code"],
                self.get_actor()
            )

            if success:
                messagebox.showinfo(
                    "Demande refusée",
                    "La demande a été refusée. Le stock n'a pas été modifié.",
                    parent=self
                )
            else:
                messagebox.showerror(
                    "Refus impossible",
                    "Le serveur n'a pas pu refuser cette demande. "
                    "Elle a peut-être déjà été traitée.",
                    parent=self
                )

            self.load_requests()

        except Exception as exc:
            print("[CORBA] Erreur refus :", repr(exc))
            messagebox.showerror(
                "Erreur CORBA",
                f"Impossible de refuser la demande :\n{exc}",
                parent=self
            )

    def destroy(self):
        # Ne pas détruire l'ORB partagé avec d'autres pages de l'application.
        super().destroy()
