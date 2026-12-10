"""Gestion locale des demandes Plateau vers les hôpitaux partenaires."""

from database.connection import get_connection


def ensure_exchange_tables():
    conn = get_connection()
    if conn is None:
        return False
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS inter_hospital_outbox (
                id INT AUTO_INCREMENT PRIMARY KEY,
                request_code VARCHAR(50) NOT NULL UNIQUE,
                sender_hospital_code VARCHAR(20) NOT NULL DEFAULT 'PLATEAU',
                receiver_hospital_code VARCHAR(20) NOT NULL DEFAULT 'USTO',
                product_code VARCHAR(50) NOT NULL,
                product_name VARCHAR(255) NOT NULL,
                quantity INT NOT NULL,
                status VARCHAR(30) NOT NULL DEFAULT 'WAITING_CONNECTION',
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP,
                INDEX idx_outbox_created (created_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS inter_hospital_history (
                id INT AUTO_INCREMENT PRIMARY KEY,
                request_code VARCHAR(50) NOT NULL,
                action VARCHAR(50) NOT NULL,
                details TEXT NULL,
                created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_exchange_history (request_code, created_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
        """)
        conn.commit()
        return True
    except Exception as exc:
        conn.rollback()
        print("[ECHANGE] Initialisation impossible :", exc)
        return False
    finally:
        if cur:
            cur.close()
        conn.close()


def create_outgoing_request(request_code, product_code, product_name, quantity):
    if not request_code or not product_code or not product_name:
        raise ValueError("Informations de demande incomplètes.")
    quantity = int(quantity)
    if quantity <= 0:
        raise ValueError("La quantité doit être positive.")

    conn = get_connection()
    if conn is None:
        raise RuntimeError("Connexion à la base Plateau impossible.")
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO inter_hospital_outbox
            (request_code, sender_hospital_code, receiver_hospital_code,
             product_code, product_name, quantity, status)
            VALUES (%s, 'PLATEAU', 'USTO', %s, %s, %s, 'SENDING')
        """, (request_code, product_code, product_name, quantity))
        cur.execute("""
            INSERT INTO inter_hospital_history (request_code, action, details)
            VALUES (%s, 'CREATED', %s)
        """, (request_code,
              f"Demande Plateau vers USTO : {product_name} ({product_code}), quantité {quantity}."))
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur:
            cur.close()
        conn.close()


def update_outgoing_status(request_code, status, details=None):
    conn = get_connection()
    if conn is None:
        raise RuntimeError("Connexion à la base Plateau impossible.")
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("UPDATE inter_hospital_outbox SET status=%s WHERE request_code=%s",
                    (str(status), request_code))
        changed = cur.rowcount > 0
        cur.execute("""
            INSERT INTO inter_hospital_history (request_code, action, details)
            VALUES (%s, %s, %s)
        """, (request_code, str(status), details or f"Statut local mis à jour : {status}."))
        conn.commit()
        return changed
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur:
            cur.close()
        conn.close()


def _notify_all_users(cur, message, request_code):
    cur.execute("SELECT id FROM users")
    for (user_id,) in cur.fetchall():
        cur.execute("""
            INSERT INTO notifications (user_id, request_code, message)
            VALUES (%s, %s, %s)
        """, (user_id, request_code, message))


def sync_remote_request_status(request_code, remote_status, product_name, product_code, quantity):
    """Synchronise le statut distant sans répéter les notifications."""
    remote_status = str(remote_status).upper()
    status_map = {
        "ACCEPTED": "WAITING_RECEIPT",
        "REJECTED": "REJECTED",
        "FAILED": "FAILED",
        "COMPLETED": "WAITING_RECEIPT",
        "PENDING": "PENDING",
    }
    new_status = status_map.get(remote_status)
    if not new_status:
        return

    conn = get_connection()
    if conn is None:
        return
    cur = None
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT status FROM inter_hospital_outbox
            WHERE request_code=%s FOR UPDATE
        """, (request_code,))
        row = cur.fetchone()
        if not row:
            return
        old_status = str(row[0]).upper()
        # Ne jamais écraser une réception déjà confirmée localement.
        if old_status == "RECEIVED":
            return
        if old_status == new_status:
            return

        cur.execute("UPDATE inter_hospital_outbox SET status=%s WHERE request_code=%s",
                    (new_status, request_code))
        detail = f"Statut reçu du serveur USTO : {remote_status}."
        cur.execute("""
            INSERT INTO inter_hospital_history (request_code, action, details)
            VALUES (%s, %s, %s)
        """, (request_code, new_status, detail))

        if new_status == "WAITING_RECEIPT":
            message = (f"Demande acceptée par USTO : {product_name} ({product_code}), "
                       f"quantité {quantity}. En attente de réception physique. "
                       "Confirmez la réception lorsque la livraison arrive.")
            _notify_all_users(cur, message, request_code)
        elif new_status == "REJECTED":
            _notify_all_users(
                cur,
                f"Votre demande à USTO pour {product_name} ({product_code}) a été refusée.",
                request_code
            )
        elif new_status == "FAILED":
            _notify_all_users(
                cur,
                f"La demande {request_code} pour {product_name} a échoué sur le serveur USTO.",
                request_code
            )
        conn.commit()
    except Exception as exc:
        conn.rollback()
        print("[ECHANGE] Synchronisation du statut impossible :", exc)
    finally:
        if cur:
            cur.close()
        conn.close()


def confirm_outgoing_receipt(request_code, actor="Utilisateur"):
    """Ajoute le stock localement une seule fois après confirmation physique."""
    conn = get_connection()
    if conn is None:
        raise RuntimeError("Connexion à la base Plateau impossible.")
    cur = None
    try:
        conn.start_transaction()
        cur = conn.cursor()
        cur.execute("""
            SELECT product_code, product_name, quantity, status
            FROM inter_hospital_outbox
            WHERE request_code=%s FOR UPDATE
        """, (request_code,))
        request = cur.fetchone()
        if not request:
            raise ValueError("Demande introuvable dans l'historique local.")

        product_code, product_name, quantity, status = request
        if str(status).upper() == "RECEIVED":
            raise ValueError("La réception de cette demande a déjà été confirmée.")
        if str(status).upper() != "WAITING_RECEIPT":
            raise ValueError("Cette demande n'est pas encore acceptée par USTO.")

        cur.execute("SELECT id FROM products WHERE product_code=%s FOR UPDATE", (product_code,))
        product = cur.fetchone()
        if not product:
            # Le produit peut exister chez USTO sans être encore au catalogue Plateau.
            # On le crée au moment de la réception pour pouvoir stocker la quantité reçue.
            cur.execute("""
                INSERT INTO products (product_code, name, category, description)
                VALUES (%s, %s, %s, %s)
            """, (
                product_code,
                product_name,
                "Transfert inter-hôpitaux",
                f"Produit ajouté automatiquement après réception de la demande {request_code}."
            ))
            product_id = cur.lastrowid
        else:
            product_id = product[0]

        cur.execute("""
            SELECT quantity FROM stock WHERE product_id=%s FOR UPDATE
        """, (product_id,))
        stock = cur.fetchone()
        if stock:
            old_quantity = int(stock[0])
            cur.execute("UPDATE stock SET quantity=quantity+%s WHERE product_id=%s",
                        (int(quantity), product_id))
        else:
            old_quantity = 0
            cur.execute("""
                INSERT INTO stock (product_id, quantity, minimum_quantity)
                VALUES (%s, %s, 0)
            """, (product_id, int(quantity)))

        new_quantity = old_quantity + int(quantity)
        cur.execute("UPDATE inter_hospital_outbox SET status='RECEIVED' WHERE request_code=%s",
                    (request_code,))
        details = (f"Réception confirmée par {actor}. {product_name} ({product_code}) : "
                   f"{quantity} unité(s) ajoutée(s). Stock : {old_quantity} → {new_quantity}.")
        cur.execute("""
            INSERT INTO inter_hospital_history (request_code, action, details)
            VALUES (%s, 'RECEIVED', %s)
        """, (request_code, details))
        _notify_all_users(
            cur,
            f"Réception confirmée : {quantity} unité(s) de {product_name} ({product_code}) "
            f"ont été ajoutées au stock Plateau. Nouveau stock : {new_quantity}.",
            request_code
        )
        conn.commit()
        return {"product_name": product_name, "quantity": int(quantity),
                "old_quantity": old_quantity, "new_quantity": new_quantity}
    except Exception:
        conn.rollback()
        raise
    finally:
        if cur:
            cur.close()
        conn.close()


def get_outgoing_requests():
    conn = get_connection()
    if conn is None:
        return []
    cur = None
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT request_code, receiver_hospital_code, product_code,
                   product_name, quantity, status, created_at
            FROM inter_hospital_outbox
            ORDER BY created_at DESC, id DESC
        """)
        return cur.fetchall()
    finally:
        if cur:
            cur.close()
        conn.close()


def get_exchange_history(limit=100):
    conn = get_connection()
    if conn is None:
        return []
    cur = None
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute("""
            SELECT request_code, action, details, created_at
            FROM inter_hospital_history
            ORDER BY created_at DESC, id DESC
            LIMIT %s
        """, (int(limit),))
        return cur.fetchall()
    finally:
        if cur:
            cur.close()
        conn.close()
