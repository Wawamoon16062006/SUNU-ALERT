import os
import mysql.connector
from mysql.connector import Error


def connexion_mysql():
    try:
        connexion = mysql.connector.connect(
            host=os.getenv("MYSQL_HOST", "localhost"),
            user=os.getenv("MYSQL_USER", "root"),
            password=os.getenv("MYSQL_PASSWORD", ""),
            database="sunu_alert"
        )

        return connexion

    except Error as erreur:
        print(f"Erreur de connexion MySQL : {erreur}")
        return None