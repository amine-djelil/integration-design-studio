[English version](017-studio-composition-review.md)

# ADR 017 — Composition complémentaire versionnée dans Studio

Décision technique, 2026-11-01 ; aucune approbation de design métier.

Ajouter un champ facultatif composition à l’entrée pilote 1.0, sans changer les
objets canoniques. Préserver design, témoin et oracle dans le SourceSnapshot déjà
lié au dossier. Recalculer le résultat dans les contrôles obligatoires du moteur.
Un écart à l’oracle est bloquant et non dérogeable ; une erreur de contrat refuse
la publication de la révision. Le changement suit le cycle de revue existant.

Exporter les éléments et références avec le dossier ; les afficher dans un onglet
Studio. Garder le périmètre synthétique et le statut complémentaire explicites :
la composition n’est pas encore la topologie primaire ni sa projection CALM.
Aucune approbation n’est créée par le chargement de l’exemple ou un test passant.

Réutiliser les sources du catalogue et les adaptations décrites dans ADR 015/016.
Voir [le parcours et ses limites](../studio-composition.fr.md).
