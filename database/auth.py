
import hashlib
import hmac

from database.connection import get_connection


ITERATIONS = 200000


def verify_password(password, stored_hash):
    try:
        salt, saved_hash = stored_hash.split("$")

        # Support both salt formats used by previous versions.
        salt_formats = [
            salt.encode("utf-8"),
            bytes.fromhex(salt)
        ]

        for salt_bytes in salt_formats:
            new_hash = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode("utf-8"),
                salt_bytes,
                ITERATIONS
            ).hex()

            if hmac.compare_digest(new_hash, saved_hash):
                return True

        return False

    except (ValueError, TypeError):
        return False


def authenticate_user(username, password):
    conn = get_connection()

    if conn is None:
        return None

    cursor = None

    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT id, username, password_hash,
                   full_name, role, email, email_verified
            FROM users
            WHERE username = %s
        """, (username,))

        user = cursor.fetchone()

        if user and verify_password(password, user["password_hash"]):
            user.pop("password_hash")
            return user

        return None

    except Exception as e:
        print("Erreur d'authentification :", e)
        return None

    finally:
        if cursor:
            cursor.close()

        conn.close()


def save_verified_email(user_id, email):
    """
    Save an email address only after successful OTP verification.
    """

    conn = get_connection()

    if conn is None:
        return False, "Connexion à la base de données impossible."

    cursor = None

    try:
        email = email.strip().lower()

        cursor = conn.cursor()

        # Prevent two accounts from using the same email.
        cursor.execute("""
            SELECT id
            FROM users
            WHERE LOWER(email) = %s
              AND id != %s
        """, (email, user_id))

        if cursor.fetchone():
            return False, "Cette adresse e-mail est déjà utilisée."

        cursor.execute("""
            UPDATE users
            SET email = %s,
                email_verified = TRUE
            WHERE id = %s
        """, (email, user_id))

        if cursor.rowcount == 0:
            return False, "Utilisateur introuvable."

        conn.commit()

        return True, "Adresse e-mail vérifiée et enregistrée."

    except Exception as e:
        conn.rollback()
        print("Erreur enregistrement e-mail :", e)

        return False, "Impossible d'enregistrer l'adresse e-mail."

    finally:
        if cursor:
            cursor.close()

        conn.close()
