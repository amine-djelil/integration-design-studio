# Démarrer IAF Studio

[English version](START-HERE.md) · [README](README.fr.md)

1. Ouvrir un terminal à la racine du dépôt et lancer `python3 -m iaf app --open` (Python 3.10 ou plus ; sous Windows : `py -3 -m iaf app --open`).
2. Dans le navigateur, choisir **Atelier de revue avancée**, puis **Explorer un cas fictif** et **Exécuter la revue**.
3. Parcourir les rapports : revue des preuves, matrice déclaré / déduit, règles de l'organisation, HLD, Detailed Design, ADR. Exporter le ZIP.
4. Pour un dossier réel : charger le PPTX, renseigner les faits avec leur citation, déclarer le style d'intégration, puis utiliser au besoin l'assistant LLM. Le prompt est préparé localement et la réponse collée est vérifiée.
5. Le Studio de conception (`/`) permet de construire un besoin et d'enregistrer des décisions versionnées.

IAF vérifie la traçabilité des déclarations ; il ne juge pas l'architecture et n'approuve rien. Guide complet : [docs/review-workbench.fr.md](docs/review-workbench.fr.md).
