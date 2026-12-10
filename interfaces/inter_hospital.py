import os
import sys
import uuid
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

from database.inter_hospital import (
    ensure_exchange_tables,
    create_outgoing_request,
    update_outgoing_status,
    get_outgoing_requests,
    get_exchange_history,
    sync_remote_request_status,
    confirm_outgoing_receipt,
)

# --------------------------------------------------
# COULEURS
# --------------------------------------------------

ORANGE = "#FF9C54"
DARK_BURGUNDY = "#4F0002"
BURGUNDY = "#720019"
RED = "#CF4146"
WHITE = "#FFFFFF"
LIGHT_BG = "#FFF8F4"
GREY = "#806C6C"
GREEN = "#27865C"


class InterHospitalApp(ctk.CTkFrame):
    """
    Client CORBA côté Hôpital Plateau.
    Plateau consulte le stock USTO et envoie ses demandes au serveur USTO.
    """

    LOCAL_HOSPITAL = "PLATEAU"
    PARTNER_HOSPITAL = "USTO"

    # server_A.ior = référence CORBA du serveur USTO.
    # Ce fichier doit être fourni par l'équipe USTO et être à la racine
    # de ce projet. Il doit correspondre au serveur USTO actuellement lancé.
    IOR_FILE = os.path.join(
        BASE_DIR,
        os.getenv("USTO_IOR_FILE", "server_A.ior")
    )

    def __init__(self, parent, user, **kwargs):
        super().__init__(parent, fg_color=LIGHT_BG, **kwargs)

        self.user = user
        self.orb = None
        self.partner = None
        self.products = []

        ensure_exchange_tables()
        self.create_interface()
        self.refresh()

    # --------------------------------------------------
    # INTERFACE
    # --------------------------------------------------

    def create_interface(self):
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=30, pady=(25, 8))

        ctk.CTkLabel(
            header,
            text="Échanges inter-hôpitaux",
            font=("Arial", 27, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(side="left")

        ctk.CTkButton(
            header,
            text="Historique",
            width=110,
            fg_color=ORANGE,
            hover_color=BURGUNDY,
            text_color=DARK_BURGUNDY,
            command=self.show_exchange_history
        ).pack(side="right", padx=(0, 8))

        ctk.CTkButton(
            header,
            text="↻ Actualiser",
            width=120,
            fg_color=BURGUNDY,
            hover_color=DARK_BURGUNDY,
            command=self.refresh
        ).pack(side="right")

        ctk.CTkLabel(
            self,
            text="Établissement demandeur : HÔPITAL PLATEAU",
            font=("Arial", 13),
            text_color=GREY
        ).pack(anchor="w", padx=33, pady=(0, 15))

        connection_card = ctk.CTkFrame(
            self,
            fg_color=WHITE,
            corner_radius=12,
            border_width=1,
            border_color="#F0D6CF"
        )
        connection_card.pack(fill="x", padx=30, pady=8)

        ctk.CTkLabel(
            connection_card,
            text="Hôpital partenaire : HÔPITAL USTO",
            font=("Arial", 16, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", padx=20, pady=(15, 5))

        self.connection_label = ctk.CTkLabel(
            connection_card,
            text="● Connexion à USTO en cours...",
            font=("Arial", 13, "bold"),
            text_color=ORANGE
        )
        self.connection_label.pack(anchor="w", padx=20, pady=(0, 15))

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=30, pady=10)
        content.grid_columnconfigure(0, weight=1)
        content.grid_columnconfigure(1, weight=1)
        content.grid_rowconfigure(0, weight=1)

        self.create_request_form(content)
        self.create_requests_section(content)

    # --------------------------------------------------
    # FORMULAIRE
    # --------------------------------------------------

    def create_request_form(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=WHITE,
            corner_radius=14,
            border_width=1,
            border_color="#F0D6CF"
        )
        card.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, 8),
            pady=5
        )

        ctk.CTkLabel(
            card,
            text="Nouvelle demande",
            font=("Arial", 19, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", padx=20, pady=(20, 15))

        ctk.CTkLabel(
            card,
            text="Produit disponible à USTO",
            text_color=GREY
        ).pack(anchor="w", padx=20)

        self.product_menu = ctk.CTkComboBox(
            card,
            values=["Serveur USTO non connecté"],
            width=300,
            state="readonly",
            command=self.on_product_selected
        )
        self.product_menu.pack(fill="x", padx=20, pady=(5, 15))
        self.product_menu.set("Serveur USTO non connecté")

        ctk.CTkLabel(
            card,
            text="Quantité souhaitée",
            text_color=GREY
        ).pack(anchor="w", padx=20)

        self.quantity_entry = ctk.CTkEntry(
            card,
            placeholder_text="Exemple : 20",
            height=40
        )
        self.quantity_entry.pack(fill="x", padx=20, pady=(5, 15))

        self.product_info = ctk.CTkLabel(
            card,
            text="Les produits de USTO apparaîtront ici après connexion.",
            text_color=GREY,
            font=("Arial", 12),
            justify="left"
        )
        self.product_info.pack(anchor="w", padx=20, pady=10)

        self.send_button = ctk.CTkButton(
            card,
            text="Envoyer la demande",
            height=45,
            fg_color=ORANGE,
            hover_color=BURGUNDY,
            text_color=DARK_BURGUNDY,
            font=("Arial", 13, "bold"),
            command=self.send_request,
            state="disabled"
        )
        self.send_button.pack(fill="x", padx=20, pady=(20, 10))

        ctk.CTkLabel(
            card,
            text="La demande sera transmise au serveur CORBA de USTO.",
            text_color=GREY,
            wraplength=350,
            justify="left"
        ).pack(anchor="w", padx=20, pady=(5, 20))

    # --------------------------------------------------
    # DEMANDES ENVOYEES
    # --------------------------------------------------

    def create_requests_section(self, parent):
        card = ctk.CTkFrame(
            parent,
            fg_color=WHITE,
            corner_radius=14,
            border_width=1,
            border_color="#F0D6CF"
        )
        card.grid(
            row=0,
            column=1,
            sticky="nsew",
            padx=(8, 0),
            pady=5
        )

        ctk.CTkLabel(
            card,
            text="Mes demandes envoyées",
            font=("Arial", 19, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", padx=20, pady=(20, 10))

        self.requests_frame = ctk.CTkScrollableFrame(
            card,
            fg_color=WHITE
        )
        self.requests_frame.pack(
            fill="both",
            expand=True,
            padx=12,
            pady=10
        )

    # --------------------------------------------------
    # CONNEXION CORBA VERS USTO
    # --------------------------------------------------

    def connect_to_partner(self):
        if not os.path.isfile(self.IOR_FILE):
            raise FileNotFoundError(
                "Fichier IOR de USTO introuvable :\n"
                f"{self.IOR_FILE}\n\n"
                "Copiez le fichier IOR actuel du serveur USTO "
                "à la racine du projet sous le nom server_A.ior."
            )

        with open(self.IOR_FILE, "r", encoding="utf-8") as ior_file:
            ior = ior_file.read().strip()

        if not ior:
            raise RuntimeError("Le fichier server_A.ior est vide.")

        if self.orb is None:
            self.orb = CORBA.ORB_init([], CORBA.ORB_ID)

        remote_object = self.orb.string_to_object(ior)
        self.partner = remote_object._narrow(StockLink.StockService)

        if self.partner is None:
            raise RuntimeError(
                "L'objet IOR ne correspond pas à StockLink.StockService."
            )

        # ping vérifie que le serveur distant répond vraiment.
        ping_response = self.partner.ping()
        print("[CORBA USTO] Ping :", ping_response)

        return True

    # --------------------------------------------------
    # CHARGER LES PRODUITS DISTANTS USTO
    # --------------------------------------------------

    def load_remote_products(self):
        if self.partner is None:
            raise RuntimeError("La connexion CORBA USTO n'est pas établie.")

        remote_products = self.partner.getAllProductsStock()
        self.products = []

        for product in remote_products:
            self.products.append({
                "product_code": str(product.product_code),
                "name": str(product.name),
                "quantity": int(product.quantity),
                "minimum_quantity": int(product.minimum_quantity),
                "status": str(product.status),
            })

        values = [
            f"{p['product_code']} - {p['name']}"
            for p in self.products
        ]

        if values:
            self.product_menu.configure(values=values)
            self.product_menu.set(values[0])
            self.on_product_selected(values[0])
        else:
            self.product_menu.configure(values=["Aucun produit disponible"])
            self.product_menu.set("Aucun produit disponible")
            self.product_info.configure(
                text="Aucun produit n'est enregistré à USTO."
            )

        print(
            f"[CORBA] {len(self.products)} produits récupérés depuis USTO."
        )

    # --------------------------------------------------
    # SELECTION PRODUIT
    # --------------------------------------------------

    def on_product_selected(self, selected):
        if " - " not in selected:
            return

        code = selected.split(" - ", 1)[0]
        product = next(
            (p for p in self.products if p["product_code"] == code),
            None
        )

        if product is None:
            return

        status_labels = {
            "IN_STOCK": "Disponible",
            "LOW_STOCK": "Stock faible",
            "OUT_OF_STOCK": "Rupture",
        }
        status = status_labels.get(product["status"], product["status"])

        self.product_info.configure(
            text=(
                f"Code : {product['product_code']}\n"
                f"Produit : {product['name']}\n"
                f"Quantité disponible à USTO : {product['quantity']}\n"
                f"Stock minimum : {product['minimum_quantity']}\n"
                f"Statut : {status}"
            )
        )

    # --------------------------------------------------
    # ENVOI REEL DE LA DEMANDE A USTO
    # --------------------------------------------------

    def send_request(self):
        if self.partner is None:
            messagebox.showerror(
                "Connexion",
                "Le serveur USTO n'est pas connecté. Cliquez sur Actualiser.",
                parent=self
            )
            return

        selected = self.product_menu.get()
        if " - " not in selected:
            messagebox.showwarning(
                "Produit",
                "Sélectionnez un produit valide.",
                parent=self
            )
            return

        try:
            quantity = int(self.quantity_entry.get().strip())
            if quantity <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning(
                "Quantité invalide",
                "Saisissez une quantité entière supérieure à zéro.",
                parent=self
            )
            return

        product_code = selected.split(" - ", 1)[0]
        product = next(
            (p for p in self.products if p["product_code"] == product_code),
            None
        )

        if product is None:
            messagebox.showerror(
                "Produit",
                "Le produit sélectionné n'existe plus dans le stock USTO.",
                parent=self
            )
            return

        if quantity > product["quantity"]:
            messagebox.showwarning(
                "Stock insuffisant",
                f"USTO possède seulement {product['quantity']} unité(s).",
                parent=self
            )
            return

        request_code = "PLT-" + uuid.uuid4().hex[:12].upper()
        created_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        request = StockLink.TransferRequest(
            request_code,
            self.LOCAL_HOSPITAL,
            self.PARTNER_HOSPITAL,
            product["product_code"],
            product["name"],
            quantity,
            "PENDING",
            created_at
        )

        self.send_button.configure(state="disabled")

        try:
            # Garder une trace locale avant l'appel distant.
            create_outgoing_request(
                request_code,
                product["product_code"],
                product["name"],
                quantity
            )

            # Appel CORBA réel : le serveur USTO enregistre la demande.
            success = self.partner.submitTransferRequest(request)

            if success:
                update_outgoing_status(
                    request_code,
                    "SENT",
                    "Demande transmise et acceptée par le serveur CORBA USTO."
                )
                self.quantity_entry.delete(0, "end")
                self.load_sent_requests()

                messagebox.showinfo(
                    "Demande envoyée",
                    f"La demande {request_code} a été reçue par le serveur USTO.",
                    parent=self
                )
            else:
                update_outgoing_status(
                    request_code,
                    "FAILED",
                    "Le serveur USTO a refusé l'enregistrement de la demande."
                )
                messagebox.showerror(
                    "Échec",
                    "Le serveur USTO a refusé l'enregistrement de la demande.",
                    parent=self
                )

        except Exception as exc:
            try:
                update_outgoing_status(
                    request_code,
                    "FAILED",
                    f"Erreur pendant l'envoi CORBA : {exc}"
                )
            except Exception:
                pass

            print("[CORBA] Erreur envoi demande :", repr(exc))
            messagebox.showerror(
                "Erreur CORBA",
                "Impossible d'envoyer la demande à USTO :\n"
                f"{exc}",
                parent=self
            )
            self.load_sent_requests()

        finally:
            if self.partner is not None:
                self.send_button.configure(state="normal")

    # --------------------------------------------------
    # DEMANDES ENVOYEES (DONNEES DISTANTES + FILE LOCALE)
    # --------------------------------------------------

    def load_sent_requests(self):
        for widget in self.requests_frame.winfo_children():
            widget.destroy()

        remote_requests = []
        remote_error = None

        if self.partner is not None:
            try:
                remote_requests = self.partner.getOutgoingRequests(
                    self.LOCAL_HOSPITAL
                )
                # Le serveur USTO est la source de vérité pour acceptation/refus.
                # On synchronise son statut dans la base locale Plateau.
                for request in remote_requests:
                    sync_remote_request_status(
                        str(request.request_code),
                        str(request.status),
                        str(request.product_name),
                        str(request.product_code),
                        int(request.quantity)
                    )
            except Exception as exc:
                remote_error = str(exc)
                print("[CORBA] Lecture demandes distantes impossible :", exc)

        try:
            local_requests = get_outgoing_requests()
        except Exception as exc:
            local_requests = []
            print("[DB] Lecture de la file locale impossible :", exc)

        local_by_code = {str(r["request_code"]): r for r in local_requests}
        displayed_codes = set()

        for request in remote_requests:
            code = str(request.request_code)
            displayed_codes.add(code)
            local = local_by_code.get(code, {})
            # Une réception confirmée localement reste RECEIVED même si
            # le serveur partenaire affiche encore ACCEPTED.
            status = str(local.get("status") or request.status)
            self._display_request(
                request_code=code,
                product_code=str(request.product_code),
                product_name=str(request.product_name),
                quantity=int(request.quantity),
                status=status,
                created_at=str(request.created_at),
                remote=True
            )

        for request in local_requests:
            code = str(request["request_code"])
            if code in displayed_codes:
                continue
            self._display_request(
                request_code=code,
                product_code=str(request["product_code"]),
                product_name=str(request["product_name"]),
                quantity=int(request["quantity"]),
                status=str(request["status"]),
                created_at=str(request.get("created_at") or ""),
                remote=False
            )

        if not remote_requests and not local_requests:
            message = (
                "Aucune demande envoyée pour le moment."
                if not remote_error
                else "Impossible de récupérer les demandes du serveur USTO."
            )
            self.show_empty_requests(message)

    def _display_request(
        self, request_code, product_code, product_name,
        quantity, status, created_at, remote
    ):
        card = ctk.CTkFrame(
            self.requests_frame,
            fg_color=LIGHT_BG,
            corner_radius=10
        )
        card.pack(fill="x", padx=5, pady=6)

        status_labels = {
            "SENDING": "Envoi en cours",
            "SENT": "Envoyée",
            "PENDING": "En attente de réponse USTO",
            "WAITING_RECEIPT": "Acceptée — en attente de réception physique",
            "RECEIVED": "Réception confirmée — stock ajouté",
            "REJECTED": "Refusée par USTO",
            "FAILED": "Échec",
            "ACCEPTED": "Acceptée — en attente de réception physique",
        }
        status_text = status_labels.get(str(status).upper(), str(status))

        ctk.CTkLabel(
            card,
            text=product_name,
            font=("Arial", 14, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", padx=12, pady=(10, 3))

        source = "Serveur USTO" if remote else "Historique local"
        ctk.CTkLabel(
            card,
            text=(
                f"Code produit : {product_code}\n"
                f"Quantité demandée : {quantity}\n"
                f"Statut : {status_text}\n"
                f"Référence : {request_code}\n"
                f"Source : {source}\n"
                f"Date : {created_at}"
            ),
            text_color=GREY,
            justify="left"
        ).pack(anchor="w", padx=12, pady=(0, 8))

        if str(status).upper() in ("WAITING_RECEIPT", "ACCEPTED"):
            ctk.CTkButton(
                card,
                text="✓ Confirmer la réception et ajouter au stock",
                height=36,
                fg_color=GREEN,
                hover_color="#1F6D49",
                command=lambda code=request_code: self.confirm_receipt(code)
            ).pack(anchor="e", padx=12, pady=(0, 12))
        elif str(status).upper() == "RECEIVED":
            ctk.CTkLabel(
                card,
                text="✓ Réception déjà confirmée — quantité ajoutée au stock",
                font=("Arial", 11, "bold"),
                text_color=GREEN
            ).pack(anchor="w", padx=12, pady=(0, 12))

    def confirm_receipt(self, request_code):
        answer = messagebox.askyesno(
            "Confirmer la réception",
            "Confirmez-vous que la livraison est physiquement arrivée à Plateau ?\n\n"
            "La quantité sera ajoutée au stock local. Cette opération ne pourra pas être répétée.",
            parent=self
        )
        if not answer:
            return

        actor = (
            self.user.get("username")
            or self.user.get("name")
            or self.user.get("email")
            or str(self.user.get("id", "Utilisateur"))
        )
        try:
            # Le serveur USTO est le fournisseur pour une demande PLATEAU -> USTO.
            # Il retire le stock distant au moment de la confirmation physique.
            if self.partner is None:
                raise RuntimeError("Le serveur CORBA USTO n'est pas connecté.")

            remote_success = self.partner.markTransferCompleted(request_code)
            if not remote_success:
                raise RuntimeError(
                    "Le serveur USTO n'a pas pu finaliser le transfert. "
                    "Vérifiez que la demande est ACCEPTED et que le stock USTO est suffisant."
                )

            # Ajout local idempotent : si cette étape échoue après le retrait distant,
            # un nouvel essai ne retirera pas une deuxième fois le stock USTO.
            result = confirm_outgoing_receipt(request_code, actor)
            messagebox.showinfo(
                "Réception confirmée",
                f"{result['quantity']} unité(s) de {result['product_name']} ajoutée(s) au stock.\n"
                f"Ancienne quantité : {result['old_quantity']}\n"
                f"Nouvelle quantité : {result['new_quantity']}",
                parent=self
            )
            self.load_sent_requests()
        except Exception as exc:
            messagebox.showerror(
                "Impossible de confirmer",
                f"{exc}\n\nSi le serveur USTO a déjà finalisé le transfert mais que "
                "l'ajout local a échoué, réessayez : la confirmation distante "
                "est protégée contre un deuxième retrait de stock.",
                parent=self
            )

    def show_empty_requests(self, message):
        ctk.CTkLabel(
            self.requests_frame,
            text=message,
            text_color=GREY,
            justify="center"
        ).pack(pady=40)

    # --------------------------------------------------
    # ACTUALISATION
    # --------------------------------------------------

    def refresh(self):
        self.connection_label.configure(
            text="● Connexion au serveur CORBA USTO...",
            text_color=ORANGE
        )
        self.send_button.configure(state="disabled")
        self.partner = None
        self.products = []

        try:
            self.connect_to_partner()
            self.load_remote_products()
            self.load_sent_requests()

            self.connection_label.configure(
                text="● Serveur CORBA USTO connecté",
                text_color=GREEN
            )

            if self.products:
                self.send_button.configure(state="normal")
            else:
                self.send_button.configure(state="disabled")

        except Exception as exc:
            self.partner = None
            self.products = []

            self.product_menu.configure(
                values=["Serveur USTO indisponible"]
            )
            self.product_menu.set("Serveur USTO indisponible")
            self.product_info.configure(
                text="Impossible de récupérer le stock distant de USTO."
            )

            self.connection_label.configure(
                text="● Serveur CORBA USTO indisponible",
                text_color=RED
            )
            self.send_button.configure(state="disabled")
            self.load_sent_requests()

            print("[CORBA] Erreur de connexion USTO :", repr(exc))

            # Afficher l'erreur précise : fichier IOR, réseau, IDL, ping, etc.
            messagebox.showerror(
                "Connexion CORBA USTO",
                f"La connexion au serveur USTO a échoué :\n\n{exc}",
                parent=self
            )

    # --------------------------------------------------
    # HISTORIQUE LOCAL
    # --------------------------------------------------

    def show_exchange_history(self):
        try:
            history = get_exchange_history()
        except Exception as exc:
            messagebox.showerror("Historique", str(exc), parent=self)
            return

        window = ctk.CTkToplevel(self)
        window.title("Historique des échanges inter-hôpitaux")
        window.geometry("760x480")
        window.transient(self.winfo_toplevel())

        ctk.CTkLabel(
            window,
            text="Historique des échanges",
            font=("Arial", 20, "bold"),
            text_color=DARK_BURGUNDY
        ).pack(anchor="w", padx=20, pady=15)

        listing = ctk.CTkScrollableFrame(window, fg_color=WHITE)
        listing.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        if not history:
            ctk.CTkLabel(
                listing,
                text="Aucun événement enregistré.",
                text_color=GREY
            ).pack(pady=30)

        for event in history:
            stamp = event["created_at"]
            stamp = stamp.strftime("%d/%m/%Y %H:%M") if stamp else ""

            ctk.CTkLabel(
                listing,
                text=(
                    f"{stamp}  |  {event['action']}  |  "
                    f"{event['request_code']}\n"
                    f"{event.get('details') or ''}"
                ),
                justify="left",
                anchor="w",
                wraplength=680,
                text_color=DARK_BURGUNDY
            ).pack(fill="x", padx=10, pady=8)

    def destroy(self):
        # L'ORB sera libéré à la fermeture de cette page/application.
        # Ne pas appeler orb.destroy() à chaque actualisation.
        super().destroy()
