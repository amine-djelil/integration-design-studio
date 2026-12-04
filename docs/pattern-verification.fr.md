[English version](pattern-verification.md)

# Recette du catalogue — 1.3.0

Exécution locale Python 3.12, 2026-11-01. Les fichiers de preuve sont joints au
paquet de livraison sous `verification/v1.3-final`.

| Contrôle exécuté | Résultat |
|---|---|
| Régression globale | 259 tests PASS en 75,478 secondes |
| Syntaxe Python, espaces, schémas, fixtures, syntaxe JavaScript | PASS |
| Bibliothèque et export | 20 fiches validées et importées, 0 ruleset activé |
| Politiques dérivées | 26 recommandations draft, opt-in |
| Modèles EIP | 23 contrôles PASS |
| Composition explicite de quatre modèles | 1 scénario PASS, oracle explicite |
| Provenance incorrecte | 7 cas rejetés |
| Wheel installé hors du dépôt | Parcours HTTP local création/revue synthétique/révision/export/relecture PASS |
| UI navigateur | 20 cartes, filtre microservices 4 cartes, liens primaires, fermeture PASS |

Le rapport du laboratoire contient les empreintes du catalogue et du code des
modèles. Le test du wheel enregistre le chemin du module installé et l’empreinte
moteur. Les anciennes preuves 1.2 concernent leur version et ne sont pas comptées
comme des essais supplémentaires de cette livraison. Aucune mesure de couverture
de code nouvelle n’a été effectuée pour 1.3. La matrice CI multiplateforme est
configurée ; son exécution distante n’a pas été observée ici.

Les contrôles ne prouvent pas la correction d’un design métier, la revue d’un
architecte indépendant, une transaction distribuée, l’équivalence entre plateformes
ou la qualité d’un agent IA. Les données et décisions de recette sont synthétiques.
