[English version](016-bounded-declarative-composition.md)

# ADR 016 — Composition EIP linéaire déclarative

Décision technique du projet, 2026-11-01 ; aucune approbation métier.

Après ADR 015, remplacer l’orchestration Python écrite à la main par une première
interprétation fermée de design JSON. Réutiliser les quatre modèles purs, les
références du catalogue et le validateur de payloads. Exiger des versions exactes,
une classification synthetic et des contrats adjacents identiques. Refuser toute
extension de paramètres implicite ou exécution de code fourni dans le design.

Conserver cette tranche en CLI et dans des fichiers de support autonomes.
Ne pas modifier les contrats canoniques ni attribuer une approbation au résultat.
L’éditeur Studio et l’intégration au dossier restent une étape distincte.
La comparaison de contrats est conservatrice, pas un calcul de compatibilité.

Voir [la sémantique, les sources et les limites](../pattern-composition.fr.md).
