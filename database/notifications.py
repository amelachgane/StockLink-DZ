
from database.connection import get_connection


def ensure_notifications_table(cursor):
    """
    Crée la table des notifications si elle n'existe pas.
    Le curseur peut être celui d'une connexion déjà ouverte.
    """
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            request_code VARCHAR(100) NULL,
            message TEXT NOT NULL,
            is_read TINYINT(1) NOT NULL DEFAULT 0,
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            INDEX idx_notifications_user (user_id),
            INDEX idx_notifications_created (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
    """)


def create_notification(user_id, message, request_code=None):
    if not user_id or not message:
        print("[NOTIFICATION] user_id ou message manquant.")
        return False

    connection = get_connection()
    if connection is None:
        return False

    cursor = None
    try:
        cursor = connection.cursor()
        ensure_notifications_table(cursor)

        cursor.execute("""
            INSERT INTO notifications
                (user_id, request_code, message)
            VALUES (%s, %s, %s)
        """, (user_id, request_code, message))

        connection.commit()
        print(f"[NOTIFICATION] Notification créée pour user_id={user_id}")
        return True

    except Exception as e:
        connection.rollback()
        print("[ERREUR NOTIFICATION]", e)
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


def notify_hospital_users(cursor, message, request_code=None):
    """
    Ajoute une notification à chaque utilisateur de l'hôpital.
    Utilise le curseur fourni par le serveur pour rester dans
    la transaction en cours.
    """
    if not message:
        return False

    try:
        ensure_notifications_table(cursor)

        cursor.execute("SELECT id FROM users")
        users = cursor.fetchall()

        if not users:
            print("[NOTIFICATION] Aucun utilisateur à notifier.")
            return True

        for user in users:
            user_id = user[0]

            cursor.execute("""
                INSERT INTO notifications
                    (user_id, request_code, message)
                VALUES (%s, %s, %s)
            """, (user_id, request_code, message))

        print(
            f"[NOTIFICATION] {len(users)} utilisateur(s) notifié(s) : "
            f"{message}"
        )
        return True

    except Exception as e:
        print("[ERREUR NOTIFICATION HÔPITAL]", e)
        raise


def get_notifications(user_id):
    if not user_id:
        print("[NOTIFICATION] Aucun identifiant utilisateur.")
        return []

    connection = get_connection()
    if connection is None:
        return []

    cursor = None
    try:
        cursor = connection.cursor(dictionary=True)
        ensure_notifications_table(cursor)

        cursor.execute("""
            SELECT
                id,
                user_id,
                request_code,
                message,
                is_read,
                created_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC, id DESC
        """, (user_id,))

        return cursor.fetchall()

    except Exception as e:
        print("[ERREUR RÉCUPÉRATION NOTIFICATIONS]", e)
        return []

    finally:
        if cursor:
            cursor.close()
        connection.close()


def mark_notification_read(notification_id, user_id):
    if not notification_id or not user_id:
        return False

    connection = get_connection()
    if connection is None:
        return False

    cursor = None
    try:
        cursor = connection.cursor()
        ensure_notifications_table(cursor)

        cursor.execute("""
            UPDATE notifications
            SET is_read = 1
            WHERE id = %s AND user_id = %s
        """, (notification_id, user_id))

        connection.commit()
        return cursor.rowcount > 0

    except Exception as e:
        connection.rollback()
        print("[ERREUR MARQUAGE NOTIFICATION]", e)
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()


def count_unread_notifications(user_id):
    if not user_id:
        return 0

    connection = get_connection()
    if connection is None:
        return 0

    cursor = None
    try:
        cursor = connection.cursor()
        ensure_notifications_table(cursor)

        cursor.execute("""
            SELECT COUNT(*)
            FROM notifications
            WHERE user_id = %s AND is_read = 0
        """, (user_id,))

        result = cursor.fetchone()
        return result[0] if result else 0

    except Exception as e:
        print("[ERREUR COMPTAGE NOTIFICATIONS]", e)
        return 0

    finally:
        if cursor:
            cursor.close()
        connection.close()


def notify_stock_status_change(product_code, old_status, new_status):
    """
    Notifie tous les utilisateurs lorsqu'un produit passe
    en stock faible ou en rupture.
    """
    if new_status not in ("LOW_STOCK", "OUT_OF_STOCK"):
        return False

    if old_status == new_status:
        return False

    connection = get_connection()
    if connection is None:
        return False

    cursor = None
    try:
        cursor = connection.cursor()
        ensure_notifications_table(cursor)

        cursor.execute("""
            SELECT name
            FROM products
            WHERE product_code = %s
        """, (product_code,))

        product = cursor.fetchone()
        if product is None:
            print(
                f"[NOTIFICATION STOCK] Produit introuvable : {product_code}"
            )
            return False

        product_name = product[0]

        if new_status == "LOW_STOCK":
            message = (
                f"Stock faible : {product_name} ({product_code}). "
                "Pensez à réapprovisionner."
            )
        else:
            message = (
                f"Rupture de stock : {product_name} ({product_code}). "
                "Quantité disponible : 0."
            )

        cursor.execute("SELECT id FROM users")
        users = cursor.fetchall()

        for user in users:
            cursor.execute("""
                INSERT INTO notifications (user_id, message)
                VALUES (%s, %s)
            """, (user[0], message))

        connection.commit()
        print("[NOTIFICATION STOCK]", message)
        return True

    except Exception as e:
        connection.rollback()
        print("[ERREUR NOTIFICATION STOCK]", e)
        return False

    finally:
        if cursor:
            cursor.close()
        connection.close()
