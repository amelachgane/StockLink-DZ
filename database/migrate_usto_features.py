"""
Met à jour la base hopital_plateau avec les tables/colonnes utilisées par
les fonctions reprises de l'hôpital USTO :

  - users.email / users.email_verified      (connexion avec code OTP par e-mail)
  - login_otps                              (codes OTP hachés)
  - transfer_requests                       (demandes reçues entre hôpitaux)
  - transfer_history                        (historique + clé unique anti-doublon)

Le script est idempotent : on peut le relancer sans risque.

Utilisation (depuis la racine du projet) :
    python database/migrate_usto_features.py
"""

import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from database.connection import get_connection


def column_exists(cursor, table, column):
    cursor.execute("""
        SELECT COUNT(*)
        FROM information_schema.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
    """, (table, column))

    return cursor.fetchone()[0] > 0


def table_exists(cursor, table):
    cursor.execute("""
        SELECT COUNT(*)
        FROM information_schema.TABLES
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
    """, (table,))

    return cursor.fetchone()[0] > 0


def index_exists(cursor, table, index_name):
    cursor.execute("""
        SELECT COUNT(*)
        FROM information_schema.STATISTICS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND INDEX_NAME = %s
    """, (table, index_name))

    return cursor.fetchone()[0] > 0


def main():
    conn = get_connection()

    if conn is None:
        print("Migration annulée : connexion à la base impossible.")
        return 1

    cursor = conn.cursor()

    try:
        # ---------- users.email ----------
        if not column_exists(cursor, "users", "email"):
            cursor.execute(
                "ALTER TABLE users ADD COLUMN email VARCHAR(255) NULL"
            )
            print("[OK] Colonne users.email ajoutée.")
        else:
            print("[--] users.email existe déjà.")

        # ---------- users.email_verified ----------
        if not column_exists(cursor, "users", "email_verified"):
            cursor.execute(
                "ALTER TABLE users "
                "ADD COLUMN email_verified BOOLEAN NOT NULL DEFAULT FALSE"
            )
            print("[OK] Colonne users.email_verified ajoutée.")
        else:
            print("[--] users.email_verified existe déjà.")

        # ---------- login_otps ----------
        if not table_exists(cursor, "login_otps"):
            cursor.execute("""
                CREATE TABLE login_otps (
                    user_id INT NOT NULL PRIMARY KEY,
                    email VARCHAR(255) NOT NULL,
                    code_hash CHAR(64) NOT NULL,
                    expires_at DATETIME NOT NULL,
                    attempts INT NOT NULL DEFAULT 0,
                    created_at DATETIME NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            print("[OK] Table login_otps créée.")
        else:
            print("[--] login_otps existe déjà.")

        # ---------- transfer_requests ----------
        if not table_exists(cursor, "transfer_requests"):
            cursor.execute("""
                CREATE TABLE transfer_requests (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    request_code VARCHAR(50) NOT NULL UNIQUE,
                    sender_hospital_code VARCHAR(20) NOT NULL,
                    receiver_hospital_code VARCHAR(20) NOT NULL,
                    product_code VARCHAR(50) NOT NULL,
                    product_name VARCHAR(255) NOT NULL,
                    quantity INT NOT NULL,
                    status VARCHAR(20) NOT NULL DEFAULT 'PENDING',
                    created_at DATETIME NOT NULL
                        DEFAULT CURRENT_TIMESTAMP,
                    INDEX idx_receiver_created
                        (receiver_hospital_code, created_at)
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            print("[OK] Table transfer_requests créée.")
        else:
            print("[--] transfer_requests existe déjà.")

        # ---------- transfer_history ----------
        if not table_exists(cursor, "transfer_history"):
            cursor.execute("""
                CREATE TABLE transfer_history (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    request_code VARCHAR(50) NULL,
                    action VARCHAR(50) NOT NULL,
                    actor VARCHAR(100) NULL,
                    details TEXT NULL,
                    created_at DATETIME NOT NULL
                        DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """)
            print("[OK] Table transfer_history créée.")
        else:
            print("[--] transfer_history existe déjà.")

        # Clé unique : une même action ne peut être enregistrée
        # qu'une seule fois pour une demande (évite les doublons).
        if not index_exists(cursor, "transfer_history",
                            "unique_transfer_receive"):
            cursor.execute("""
                SELECT request_code, action, COUNT(*)
                FROM transfer_history
                WHERE request_code IS NOT NULL
                GROUP BY request_code, action
                HAVING COUNT(*) > 1
            """)
            duplicates = cursor.fetchall()

            if duplicates:
                print("[!!] Clé unique NON ajoutée : doublons existants "
                      "dans transfer_history :")
                for row in duplicates:
                    print("     ", row)
                print("     Supprimez les doublons puis relancez le script.")
            else:
                cursor.execute("""
                    ALTER TABLE transfer_history
                    ADD UNIQUE KEY unique_transfer_receive
                    (request_code, action)
                """)
                print("[OK] Clé unique unique_transfer_receive ajoutée.")
        else:
            print("[--] unique_transfer_receive existe déjà.")

        conn.commit()
        print("\nMigration terminée.")
        return 0

    except Exception as e:
        conn.rollback()
        print("Erreur pendant la migration :", e)
        return 1

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
