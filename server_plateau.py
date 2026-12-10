
import sys
import os

# ==========================================
# 1. CONFIGURATION DES CHEMINS DU PROJET
# ==========================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = BASE_DIR
IDL_DIR = os.path.join(PROJECT_DIR, "idl")

# Ajouter les dossiers AVANT les imports CORBA
sys.path.insert(0, IDL_DIR)
sys.path.insert(0, PROJECT_DIR)

# ==========================================
# 2. IMPORTS
# ==========================================

from omniORB import CORBA
import StockLink_idl
import StockLink
import StockLink__POA

from dotenv import load_dotenv

from database.connection_plateau import get_plateau_connection
from database.notifications import (
    notify_stock_status_change,
    notify_hospital_users
)

# Le fichier .env contient SERVER_IP (adresse Tailscale de ce PC)
load_dotenv(os.path.join(PROJECT_DIR, ".env"))

NOM_HOPITAL = "PLATEAU"
SERVER_IP = os.getenv("SERVER_IP", "192.168.1.12")
SERVER_PORT = 5002


# ==========================================
# FONCTIONS UTILITAIRES (TRANSFERTS)
# ==========================================

def get_product_status_from_values(quantity, minimum_quantity):
    if quantity <= 0:
        return "OUT_OF_STOCK"

    if quantity <= minimum_quantity:
        return "LOW_STOCK"

    return "IN_STOCK"


def record_transfer_history(cursor, request_code, action, actor, details):
    cursor.execute(
        """
        INSERT INTO transfer_history
        (request_code, action, actor, details)
        VALUES (%s, %s, %s, %s)
        """,
        (request_code, action, actor, details)
    )


def close_database(connection, cursor):
    if cursor:
        cursor.close()

    if connection:
        connection.close()


def transfer_request_to_corba(row):
    created_at = row[7]

    if created_at is not None:
        created_at = str(created_at)
    else:
        created_at = ""

    return StockLink.TransferRequest(
        str(row[0]),
        str(row[1]),
        str(row[2]),
        str(row[3]),
        str(row[4]),
        int(row[5]),
        str(row[6]),
        created_at
    )


# ==========================================
# 3. SERVANT CORBA PLATEAU
# ==========================================

class StockServicePlateau(StockLink__POA.StockService):

    def ping(self):
        return "Serveur CORBA Plateau operationnel"

    def sendMessage(self, message):
        print("[CLIENT USTO] Message :", message)
        return "Message recu par le serveur Plateau"

    def add(self, a, b):
        return a + b

    # --------------------------------------
    # STOCK TOTAL (LECTURE SEULE)
    # --------------------------------------

    def getStock(self):
        connection = get_plateau_connection()

        if connection is None:
            print("[ERREUR] Connexion base Plateau impossible")
            return -1

        cursor = None

        try:
            cursor = connection.cursor()
            cursor.execute(
                "SELECT COALESCE(SUM(quantity), 0) FROM stock"
            )
            result = cursor.fetchone()
            return int(result[0])

        except Exception as e:
            print("[ERREUR] Lecture stock total :", e)
            return -1

        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    # --------------------------------------
    # STOCK D'UN PRODUIT (LECTURE SEULE)
    # --------------------------------------

    def getProductStock(self, product_code):
        connection = get_plateau_connection()

        if connection is None:
            print("[ERREUR] Connexion base Plateau impossible")
            return -1

        cursor = None

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT s.quantity
                FROM stock s
                INNER JOIN products p ON p.id = s.product_id
                WHERE p.product_code = %s
            """, (product_code,))

            result = cursor.fetchone()

            if result is None:
                return -1

            return int(result[0])

        except Exception as e:
            print("[ERREUR] Lecture stock produit :", e)
            return -1

        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    # --------------------------------------
    # STATUT D'UN PRODUIT
    # --------------------------------------

    def getProductStatus(self, product_code):
        connection = get_plateau_connection()

        if connection is None:
            return "DATABASE_ERROR"

        cursor = None

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT s.quantity, s.minimum_quantity
                FROM stock s
                INNER JOIN products p ON p.id = s.product_id
                WHERE p.product_code = %s
            """, (product_code,))

            result = cursor.fetchone()

            if result is None:
                return "NOT_FOUND"

            quantity, minimum_quantity = result

            if quantity == 0:
                return "OUT_OF_STOCK"
            elif quantity <= minimum_quantity:
                return "LOW_STOCK"
            else:
                return "IN_STOCK"

        except Exception as e:
            print("[ERREUR] Lecture statut produit :", e)
            return "DATABASE_ERROR"

        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    # --------------------------------------
    # OPERATIONS DE MODIFICATION DESACTIVEES
    # --------------------------------------
    # On ne modifie aucun stock pendant les tests.

    def addStock(self, quantity):
        print("[INFO] Modification du stock desactivee pendant les tests.")

    def removeStock(self, quantity):
        print("[INFO] Modification du stock desactivee pendant les tests.")
        return False

    def addProductStock(self, product_code, quantity):
        print("[INFO] Ajout de stock desactive pendant les tests.")

    def removeProductStock(self, product_code, quantity):
        print("[INFO] Retrait de stock desactive pendant les tests.")
        return False

    # --------------------------------------
    # LISTE DE TOUS LES PRODUITS
    # --------------------------------------

    def getAllProductsStock(self):
        connection = get_plateau_connection()

        if connection is None:
            print("[ERREUR] Connexion a la base Plateau impossible")
            return []

        cursor = None

        try:
            cursor = connection.cursor()

            cursor.execute("""
                SELECT
                    p.product_code,
                    p.name,
                    s.quantity,
                    s.minimum_quantity
                FROM products p
                INNER JOIN stock s ON p.id = s.product_id
                ORDER BY p.name
            """)

            rows = cursor.fetchall()
            products = []

            for row in rows:
                product_code, name, quantity, minimum_quantity = row

                if quantity == 0:
                    status = "OUT_OF_STOCK"
                elif quantity <= minimum_quantity:
                    status = "LOW_STOCK"
                else:
                    status = "IN_STOCK"

                product = StockLink.ProductStock(
                    product_code,
                    name,
                    quantity,
                    minimum_quantity,
                    status
                )

                products.append(product)

            print("[CORBA] Produits transmis :", len(products))
            return products

        except Exception as e:
            print("[ERREUR] Lecture du stock :", e)
            return []

        finally:
            if cursor is not None:
                cursor.close()
            connection.close()


    # ==========================================
    # TRANSFERTS ENTRE HOPITAUX
    # ==========================================

    # 1. Recevoir une demande envoyee par l'autre hopital
    def submitTransferRequest(self, request):
        connection = None
        cursor = None

        try:
            request_code = str(request.request_code)
            sender = str(request.sender_hospital_code)
            receiver = str(request.receiver_hospital_code)
            product_code = str(request.product_code)
            product_name = str(request.product_name)
            quantity = int(request.quantity)

            if (
                not request_code
                or not product_code
                or not product_name
                or quantity <= 0
                or receiver != NOM_HOPITAL
                or sender == NOM_HOPITAL
            ):
                print("[TRANSFERT PLATEAU] Demande invalide.")
                return False

            connection = get_plateau_connection()

            if connection is None:
                return False

            cursor = connection.cursor()

            # Protection contre un nouvel envoi du meme identifiant
            cursor.execute(
                """
                SELECT sender_hospital_code,
                       receiver_hospital_code,
                       product_code,
                       quantity
                FROM transfer_requests
                WHERE request_code = %s
                """,
                (request_code,)
            )

            existing = cursor.fetchone()

            if existing:
                return (
                    existing[0] == sender
                    and existing[1] == receiver
                    and existing[2] == product_code
                    and int(existing[3]) == quantity
                )

            cursor.execute(
                """
                INSERT INTO transfer_requests
                (
                    request_code,
                    sender_hospital_code,
                    receiver_hospital_code,
                    product_code,
                    product_name,
                    quantity,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, 'PENDING')
                """,
                (
                    request_code,
                    sender,
                    receiver,
                    product_code,
                    product_name,
                    quantity
                )
            )

            record_transfer_history(
                cursor,
                request_code,
                "REQUEST_RECEIVED",
                sender,
                f"Demande reçue par {NOM_HOPITAL}. "
                f"Produit : {product_name} ({product_code}), "
                f"quantité demandée : {quantity}."
            )
            notify_hospital_users(
                cursor,
                f"Nouvelle demande de transfert reçue de {sender}. "
                f"Produit : {product_name} ({product_code}), "
                f"quantité demandée : {quantity}.",
                request_code
            )

            connection.commit()

            print("[TRANSFERT PLATEAU] Nouvelle demande reçue :", request_code)

            return True

        except Exception as e:
            if connection:
                connection.rollback()

            print("[ERREUR submitTransferRequest PLATEAU]", e)

            return False

        finally:
            close_database(connection, cursor)

    # 2. Demandes recues
    def getIncomingRequests(self, hospital_code):
        connection = None
        cursor = None

        try:
            if hospital_code != NOM_HOPITAL:
                return []

            connection = get_plateau_connection()

            if connection is None:
                return []

            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    request_code,
                    sender_hospital_code,
                    receiver_hospital_code,
                    product_code,
                    product_name,
                    quantity,
                    status,
                    created_at
                FROM transfer_requests
                WHERE receiver_hospital_code = %s
                ORDER BY created_at DESC
                """,
                (NOM_HOPITAL,)
            )

            return [transfer_request_to_corba(row) for row in cursor.fetchall()]

        except Exception as e:
            print("[ERREUR getIncomingRequests PLATEAU]", e)
            return []

        finally:
            close_database(connection, cursor)

    # 3. Demandes envoyees
    def getOutgoingRequests(self, hospital_code):
        connection = None
        cursor = None

        try:
            connection = get_plateau_connection()

            if connection is None:
                return []

            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    request_code,
                    sender_hospital_code,
                    receiver_hospital_code,
                    product_code,
                    product_name,
                    quantity,
                    status,
                    created_at
                FROM transfer_requests
                WHERE sender_hospital_code = %s
                ORDER BY created_at DESC
                """,
                (hospital_code,)
            )

            return [transfer_request_to_corba(row) for row in cursor.fetchall()]

        except Exception as e:
            print("[ERREUR getOutgoingRequests PLATEAU]", e)
            return []

        finally:
            close_database(connection, cursor)

    # 4. Accepter une demande : vérifier le stock sans le retirer.
    # Le retrait réel est effectué uniquement lorsque le demandeur
    # confirme la réception physique via markTransferCompleted().
    def acceptTransferRequest(self, request_code, actor):
        connection = None
        cursor = None

        try:
            connection = get_plateau_connection()
            if connection is None:
                return False

            connection.start_transaction()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    sender_hospital_code,
                    receiver_hospital_code,
                    product_code,
                    product_name,
                    quantity,
                    status
                FROM transfer_requests
                WHERE request_code = %s
                FOR UPDATE
                """,
                (request_code,)
            )
            request = cursor.fetchone()

            if not request:
                connection.rollback()
                return False

            sender, receiver, product_code, product_name, quantity, status = request
            quantity = int(quantity)

            if receiver != NOM_HOPITAL or status != "PENDING":
                connection.rollback()
                return False

            cursor.execute(
                """
                SELECT s.quantity
                FROM stock s
                INNER JOIN products p ON p.id = s.product_id
                WHERE p.product_code = %s
                FOR UPDATE
                """,
                (product_code,)
            )
            stock = cursor.fetchone()
            available = int(stock[0]) if stock else 0

            if not stock or available < quantity:
                cursor.execute(
                    "UPDATE transfer_requests SET status = 'FAILED' WHERE request_code = %s",
                    (request_code,)
                )
                record_transfer_history(
                    cursor,
                    request_code,
                    "TRANSFER_FAILED",
                    actor,
                    f"Stock insuffisant. Disponible : {available}, demandé : {quantity}."
                )
                notify_hospital_users(
                    cursor,
                    f"Demande {request_code} impossible : stock Plateau insuffisant "
                    f"pour {product_name} ({product_code}). Disponible : {available}, "
                    f"demandé : {quantity}.",
                    request_code
                )
                connection.commit()
                return False

            cursor.execute(
                """
                UPDATE transfer_requests
                SET status = 'ACCEPTED'
                WHERE request_code = %s AND status = 'PENDING'
                """,
                (request_code,)
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return False

            record_transfer_history(
                cursor,
                request_code,
                "TRANSFER_ACCEPTED",
                actor,
                f"Demande acceptée. Produit : {product_name} ({product_code}), "
                f"quantité : {quantity}. Le stock sera retiré uniquement après "
                f"la confirmation physique de réception par {sender}. "
                f"Stock actuellement disponible : {available}."
            )
            notify_hospital_users(
                cursor,
                f"Demande de transfert {request_code} acceptée. Produit : "
                f"{product_name} ({product_code}), quantité : {quantity}. "
                f"En attente de la confirmation de réception par {sender}. "
                f"Aucun stock n'a encore été retiré.",
                request_code
            )

            connection.commit()
            print("[PLATEAU] Demande acceptée sans retrait de stock :", request_code)
            return True

        except Exception as e:
            if connection:
                connection.rollback()
            print("[ERREUR acceptTransferRequest PLATEAU]", e)
            return False

        finally:
            close_database(connection, cursor)

    # 5. Refuser une demande
    def rejectTransferRequest(self, request_code, actor):
        connection = None
        cursor = None

        try:
            connection = get_plateau_connection()

            if connection is None:
                return False

            connection.start_transaction()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT receiver_hospital_code, status
                FROM transfer_requests
                WHERE request_code = %s
                FOR UPDATE
                """,
                (request_code,)
            )

            request = cursor.fetchone()

            if not request:
                connection.rollback()
                return False

            receiver, status = request

            if receiver != NOM_HOPITAL or status != "PENDING":
                connection.rollback()
                return False

            cursor.execute(
                "UPDATE transfer_requests SET status = 'REJECTED' "
                "WHERE request_code = %s",
                (request_code,)
            )

            record_transfer_history(
                cursor,
                request_code,
                "TRANSFER_REJECTED",
                actor,
                "La demande de transfert a été refusée."
            )
            notify_hospital_users(
                cursor,
                f"Demande de transfert {request_code} refusée. "
                f"Aucun stock n'a été retiré.",
                request_code
            )

            connection.commit()

            print("[PLATEAU] Demande refusée :", request_code)

            return True

        except Exception as e:
            if connection:
                connection.rollback()

            print("[ERREUR rejectTransferRequest PLATEAU]", e)

            return False

        finally:
            close_database(connection, cursor)

    # 6. Receptionner le stock (appele chez le demandeur)
    def receiveTransferredStock(self, request_code):
        connection = None
        cursor = None
        notification_data = None

        try:
            connection = get_plateau_connection()

            if connection is None:
                return False

            connection.start_transaction()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    sender_hospital_code,
                    receiver_hospital_code,
                    product_code,
                    product_name,
                    quantity,
                    status
                FROM transfer_requests
                WHERE request_code = %s
                FOR UPDATE
                """,
                (request_code,)
            )

            request = cursor.fetchone()

            if not request:
                connection.rollback()
                return False

            sender, receiver, product_code, product_name, quantity, status = request

            if sender != NOM_HOPITAL or status not in ("ACCEPTED", "COMPLETED"):
                connection.rollback()
                return False

            # Ne jamais ajouter deux fois le meme stock
            cursor.execute(
                """
                SELECT id
                FROM transfer_history
                WHERE request_code = %s
                AND action = 'STOCK_TRANSFER_RECEIVED'
                """,
                (request_code,)
            )

            if cursor.fetchone():
                cursor.execute(
                    "UPDATE transfer_requests SET status = 'COMPLETED' "
                    "WHERE request_code = %s",
                    (request_code,)
                )

                connection.commit()

                return True

            cursor.execute(
                """
                SELECT s.quantity, s.minimum_quantity
                FROM stock s
                INNER JOIN products p ON p.id = s.product_id
                WHERE p.product_code = %s
                FOR UPDATE
                """,
                (product_code,)
            )

            stock = cursor.fetchone()

            if not stock:
                connection.rollback()
                print("[PLATEAU] Produit absent pour la réception :", product_code)
                return False

            old_quantity = int(stock[0])
            minimum_quantity = int(stock[1])

            old_status = get_product_status_from_values(
                old_quantity,
                minimum_quantity
            )

            cursor.execute(
                """
                UPDATE stock s
                INNER JOIN products p ON p.id = s.product_id
                SET s.quantity = s.quantity + %s
                WHERE p.product_code = %s
                """,
                (quantity, product_code)
            )

            if cursor.rowcount != 1:
                connection.rollback()
                return False

            new_quantity = old_quantity + quantity

            new_status = get_product_status_from_values(
                new_quantity,
                minimum_quantity
            )

            record_transfer_history(
                cursor,
                request_code,
                "STOCK_TRANSFER_RECEIVED",
                NOM_HOPITAL,
                f"Réception confirmée. Produit : {product_name} "
                f"({product_code}). Quantité reçue : {quantity}. "
                f"Ancien stock : {old_quantity}. "
                f"Nouveau stock : {new_quantity}."
            )

            cursor.execute(
                "UPDATE transfer_requests SET status = 'COMPLETED' "
                "WHERE request_code = %s",
                (request_code,)
            )

            connection.commit()

            notification_data = (product_code, old_status, new_status)

            print(
                "[PLATEAU] Réception terminée :",
                request_code,
                "| Quantité ajoutée :",
                quantity
            )

        except Exception as e:
            if connection:
                connection.rollback()

            print("[ERREUR receiveTransferredStock PLATEAU]", e)

            return False

        finally:
            close_database(connection, cursor)

        if notification_data and notification_data[1] != notification_data[2]:
            notify_stock_status_change(*notification_data)

        return True

    # 7. Confirmation finale appelée par l'hôpital demandeur.
    # Plateau est le fournisseur lorsque receiver_hospital_code == PLATEAU.
    # Le stock est retiré ici, une seule fois, après confirmation physique.
    def markTransferCompleted(self, request_code):
        connection = None
        cursor = None
        notification_data = None

        try:
            connection = get_plateau_connection()
            if connection is None:
                return False

            connection.start_transaction()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT
                    sender_hospital_code,
                    receiver_hospital_code,
                    product_code,
                    product_name,
                    quantity,
                    status
                FROM transfer_requests
                WHERE request_code = %s
                FOR UPDATE
                """,
                (request_code,)
            )
            request = cursor.fetchone()

            if not request:
                connection.rollback()
                return False

            sender, receiver, product_code, product_name, quantity, status = request
            quantity = int(quantity)

            # Plateau doit être le fournisseur / destinataire de la demande.
            if receiver != NOM_HOPITAL:
                connection.rollback()
                return False

            # Idempotence : si la transaction a déjà abouti, ne rien retirer.
            if status == "COMPLETED":
                connection.commit()
                return True

            if status != "ACCEPTED":
                connection.rollback()
                return False

            cursor.execute(
                """
                SELECT s.quantity, s.minimum_quantity
                FROM stock s
                INNER JOIN products p ON p.id = s.product_id
                WHERE p.product_code = %s
                FOR UPDATE
                """,
                (product_code,)
            )
            stock = cursor.fetchone()

            if not stock:
                connection.rollback()
                print("[PLATEAU] Produit fournisseur introuvable :", product_code)
                return False

            old_quantity = int(stock[0])
            minimum_quantity = int(stock[1])
            if old_quantity < quantity:
                connection.rollback()
                print(
                    "[PLATEAU] Stock insuffisant au moment de la confirmation :",
                    request_code,
                    "disponible =", old_quantity,
                    "demandé =", quantity
                )
                return False

            old_status = get_product_status_from_values(old_quantity, minimum_quantity)

            cursor.execute(
                """
                UPDATE stock s
                INNER JOIN products p ON p.id = s.product_id
                SET s.quantity = s.quantity - %s
                WHERE p.product_code = %s
                  AND s.quantity >= %s
                """,
                (quantity, product_code, quantity)
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return False

            new_quantity = old_quantity - quantity
            new_status = get_product_status_from_values(new_quantity, minimum_quantity)

            cursor.execute(
                """
                UPDATE transfer_requests
                SET status = 'COMPLETED'
                WHERE request_code = %s AND status = 'ACCEPTED'
                """,
                (request_code,)
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return False

            record_transfer_history(
                cursor,
                request_code,
                "TRANSFER_COMPLETED",
                sender,
                f"Réception physique confirmée par {sender}. Produit : "
                f"{product_name} ({product_code}). Quantité retirée du stock "
                f"Plateau : {quantity}. Ancien stock : {old_quantity}. "
                f"Nouveau stock : {new_quantity}."
            )
            notify_hospital_users(
                cursor,
                f"Transfert {request_code} terminé : {sender} a confirmé la réception. "
                f"{quantity} unité(s) de {product_name} ({product_code}) ont été "
                f"retirées du stock Plateau. Stock restant : {new_quantity}.",
                request_code
            )

            connection.commit()
            notification_data = (product_code, old_status, new_status)
            print(
                "[PLATEAU] Transfert confirmé :", request_code,
                "| Quantité retirée :", quantity
            )

        except Exception as e:
            if connection:
                connection.rollback()
            print("[ERREUR markTransferCompleted PLATEAU]", e)
            return False

        finally:
            close_database(connection, cursor)

        if notification_data and notification_data[1] != notification_data[2]:
            notify_stock_status_change(*notification_data)

        return True


# ==========================================
# 4. INITIALISATION DU SERVEUR CORBA
# ==========================================

orb_args = [
    sys.argv[0],
    "-ORBendPoint",
    f"giop:tcp:0.0.0.0:{SERVER_PORT}",
    "-ORBendPointPublish",
    f"giop:tcp:{SERVER_IP}:{SERVER_PORT}"
]

orb = CORBA.ORB_init(orb_args, CORBA.ORB_ID)

poa = orb.resolve_initial_references("RootPOA")

service = StockServicePlateau()

object_ref = poa.servant_to_reference(service)

# Generer la reference CORBA
ior = orb.object_to_string(object_ref)

# Enregistrer le fichier IOR dans le dossier du projet
ior_path = os.path.join(PROJECT_DIR, "server_plateau.ior")

with open(ior_path, "w") as file:
    file.write(ior)

# Activer le serveur
poa_manager = poa._get_the_POAManager()
poa_manager.activate()


# ==========================================
# 5. DEMARRAGE
# ==========================================

print("===================================")
print("     STOCKLINK - SERVEUR PLATEAU")
print("===================================")
print("Adresse :", SERVER_IP)
print("Port :", SERVER_PORT)
print("Serveur demarre avec succes !")
print("En attente des clients USTO...")

orb.run()
