import os

import mysql.connector
from dotenv import load_dotenv

# Les paramètres viennent du fichier .env à la racine du projet
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def get_plateau_connection():
    try:
        connection = mysql.connector.connect(
            host=os.getenv("DB_HOST", "localhost"),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "hopital_plateau"),
            port=int(os.getenv("DB_PORT", "3306"))
        )

        print("Connexion à la base Plateau réussie !")
        return connection

    except mysql.connector.Error as e:
        print("Erreur de connexion Plateau :", e)
        return None
