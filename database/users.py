
import hashlib
import secrets
import re

from database.connection import get_connection


ITERATIONS = 200000


# ---------------- PASSWORD ----------------

def hash_password(password):
    salt = secrets.token_hex(16)

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        ITERATIONS
    ).hex()

    return f"{salt}${password_hash}"


# ---------------- EMAIL ----------------

def is_valid_email(email):
    if not email:
        return False

    return re.match(
        r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        email.strip()
    ) is not None


# ---------------- GET USERS ----------------

def get_all_users():
    conn = get_connection()

    if conn is None:
        return []

    cursor = None

    try:
        cursor = conn.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                id,
                username,
                full_name,
                email,
                email_verified,
                role,
                created_at
            FROM users
            ORDER BY id DESC
        """)

        return cursor.fetchall()

    except Exception as e:
        print("Erreur récupération utilisateurs :", e)
        return []

    finally:
        if cursor:
            cursor.close()
        conn.close()


# ---------------- ADD USER ----------------

def add_user(username, full_name, password, role, email=None):
    conn = get_connection()

    if conn is None:
        return False, "Connexion à la base de données impossible."

    cursor = None

    try:
        username = username.strip()
        full_name = full_name.strip()

        if not username or not full_name or not password:
            return False, "Veuillez remplir tous les champs obligatoires."

        if role not in ("admin", "agent"):
            return False, "Rôle invalide."

        # Les e-mails ne sont pas définis par l'administrateur.
        # Chaque utilisateur vérifie son propre e-mail à la connexion.
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE username = %s",
            (username,)
        )

        if cursor.fetchone():
            return False, "Cet identifiant existe déjà."

        password_hash = hash_password(password)

        cursor.execute("""
            INSERT INTO users (
                username,
                password_hash,
                full_name,
                email,
                email_verified,
                role
            )
            VALUES (%s, %s, %s, NULL, FALSE, %s)
        """, (
            username,
            password_hash,
            full_name,
            role
        ))

        conn.commit()

        return True, "Utilisateur ajouté avec succès."

    except Exception as e:
        conn.rollback()
        print("Erreur ajout utilisateur :", e)
        return False, "Erreur lors de l'ajout de l'utilisateur."

    finally:
        if cursor:
            cursor.close()
        conn.close()


# ---------------- UPDATE USER ----------------

def update_user(
    user_id,
    username,
    full_name,
    role,
    password=None
):
    conn = get_connection()

    if conn is None:
        return False, "Connexion à la base de données impossible."

    cursor = None

    try:
        username = username.strip()
        full_name = full_name.strip()

        if not username or not full_name:
            return False, "Le nom et l'identifiant sont obligatoires."

        if role not in ("admin", "agent"):
            return False, "Rôle invalide."

        cursor = conn.cursor()

        # Vérifier que l'identifiant n'est pas déjà utilisé.
        cursor.execute("""
            SELECT id
            FROM users
            WHERE username = %s AND id != %s
        """, (username, user_id))

        if cursor.fetchone():
            return False, "Cet identifiant est déjà utilisé."

        # Vérifier que l'utilisateur existe.
        cursor.execute(
            "SELECT id FROM users WHERE id = %s",
            (user_id,)
        )

        if not cursor.fetchone():
            return False, "Utilisateur introuvable."

        # Modifier les informations sans toucher à l'e-mail.
        if password:
            password_hash = hash_password(password)

            cursor.execute("""
                UPDATE users
                SET username = %s,
                    full_name = %s,
                    role = %s,
                    password_hash = %s
                WHERE id = %s
            """, (
                username,
                full_name,
                role,
                password_hash,
                user_id
            ))

        else:
            cursor.execute("""
                UPDATE users
                SET username = %s,
                    full_name = %s,
                    role = %s
                WHERE id = %s
            """, (
                username,
                full_name,
                role,
                user_id
            ))

        conn.commit()

        return True, "Utilisateur modifié avec succès."

    except Exception as e:
        conn.rollback()
        print("Erreur modification utilisateur :", e)
        return False, "Erreur lors de la modification."

    finally:
        if cursor:
            cursor.close()
        conn.close()


# ---------------- DELETE USER ----------------

def delete_user(user_id):
    conn = get_connection()

    if conn is None:
        return False, "Connexion à la base de données impossible."

    cursor = None

    try:
        cursor = conn.cursor()

        # Supprimer les éventuels codes OTP associés.
        cursor.execute(
            "DELETE FROM login_otps WHERE user_id = %s",
            (user_id,)
        )

        cursor.execute(
            "DELETE FROM users WHERE id = %s",
            (user_id,)
        )

        if cursor.rowcount == 0:
            conn.rollback()
            return False, "Utilisateur introuvable."

        conn.commit()

        return True, "Utilisateur supprimé avec succès."

    except Exception as e:
        conn.rollback()
        print("Erreur suppression utilisateur :", e)
        return False, "Impossible de supprimer cet utilisateur."

    finally:
        if cursor:
            cursor.close()
        conn.close()
