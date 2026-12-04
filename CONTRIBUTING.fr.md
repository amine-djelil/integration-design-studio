# Contribuer

[English version](CONTRIBUTING.md) · [Index de la documentation (anglais)](docs/README.md)


Lire AGENTS.md et la conception avant de modifier un module. Préserver les frontières
et les trois familles d’échange. Proposer des cas synthétiques ou des données dont
les droits et la confidentialité permettent l’utilisation. Ne pas importer des
configurations d’entreprise, secrets, contrats internes ou données personnelles.

Pour une règle : préciser source, owner, méthode, applicabilité, obligation et
possibilité de dérogation ; fournir un cas positif, négatif et inconnu pertinent.
Pour un adaptateur : déclarer ce qui est documenté, testé localement, observé sur
plateforme et non supporté. Ne pas présenter une simulation comme une preuve native.

Exécuter les tests et tools/check.py. Les scripts `tools/*.py` importent le paquet `iaf` :
depuis un clone, installer le paquet en mode éditable (`pip install -e .`) ou préfixer la
commande par `PYTHONPATH=.`, sinon une version installée dans site-packages serait utilisée
à la place de l'arbre de travail (les fixtures `technical_warrants` seraient alors ré-épinglées
avec le mauvais moteur). Après tout changement du résultat d'évaluation ou de la version,
rejouer `PYTHONPATH=. python tools/build_technical_warrant_fixtures.py`. La CI ajoute une vérification mais ne constitue
pas une approbation d’architecture. Tout changement incompatible de schéma ou de
mode de gouvernance nécessite un ADR.
