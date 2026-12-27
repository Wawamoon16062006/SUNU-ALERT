from db_et_outils import connexion_mysql

connexion = connexion_mysql()

if connexion is not None:
    print("Connexion MySQL réussie !")
    connexion.close()
else:
    print("Échec de la connexion MySQL.")