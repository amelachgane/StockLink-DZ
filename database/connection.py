
import os
import mysql.connector
from mysql.connector import Error
from dotenv import load_dotenv

# Charger les paramètres depuis le fichier .env à la racine du projet
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_FILE = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_FILE)


def get_connection():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "hopital_plateau"),
            port=int(os.getenv("DB_PORT", "3306"))
        )

        if connection.is_connected():
            print(
                "Connexion MySQL réussie ! Base :",
                os.getenv("DB_NAME", "hopital_plateau")
            )
            return connection

        connection.close()

    except Error as e:
        print("Erreur de connexion MySQL :", e)

    except ValueError:
        print("Erreur : DB_PORT doit être un nombre.")

    return None
