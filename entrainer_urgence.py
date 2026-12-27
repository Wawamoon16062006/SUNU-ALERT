"""Entraîne et teste le classifieur d'urgence à partir de messages_urgence.csv."""
import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer      # transforme un texte en nombres
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

d = pd.read_csv("messages_urgence.csv")


def nouveau_modele():
    return make_pipeline(
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)),  # morceaux de 3 à 5 lettres : tolère les fautes
        LogisticRegression(class_weight="balanced", C=5, max_iter=2000),
    )


# Test sur des messages jamais vus : une situation (français + wolof) reste du même côté
predit = cross_val_predict(nouveau_modele(), d.message, d.classe, groups=d.groupe, cv=GroupKFold(5))
print(classification_report(d.classe, predit, digits=2))
classes = ["information", "risque", "danger_immediat"]
print(pd.DataFrame(confusion_matrix(d.classe, predit, labels=classes), index=classes, columns=classes))

joblib.dump(nouveau_modele().fit(d.message, d.classe), "modele_urgence.joblib")
print(f"Modèle enregistré ({len(d)} messages).")
