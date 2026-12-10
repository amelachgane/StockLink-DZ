
from database.connection import get_connection


def record_history(action, actor=None, details=None, request_code=None):
    """Enregistre une opération dans l'historique."""

    conn = get_connection()

    if conn is None:
        return False

    cursor = None

    try:
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO transfer_history
                (request_code, action, actor, details)
            VALUES (%s, %s, %s, %s)
        """, (request_code, action, actor, details))

        conn.commit()
        return True

    except Exception as e:
        conn.rollback()
        print("Erreur enregistrement historique :", e)
        return False

    finally:
        if cursor:
            cursor.close()
        conn.close()


def get_history():
    """Récupère toutes les opérations de l'historique."""

    conn = get_connection()

    if conn is None:
        return []

    cursor = None

    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                id,
                request_code,
                action,
                actor,
                details,
                action_date
            FROM transfer_history
            ORDER BY action_date DESC, id DESC
        """)

        return cursor.fetchall()

    except Exception as e:
        print("Erreur récupération historique :", e)
        return []

    finally:
        if cursor:
            cursor.close()
        conn.close()
