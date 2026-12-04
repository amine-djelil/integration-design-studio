[English version](related-work.md)

# Fondations et positionnement

Le dépôt formalise une méthode outillée d’architecture d’intégration. Il ne revendique
ni l’invention des patterns, des ADR, des contrats versionnés ou du contrôle humain,
ni une originalité scientifique non démontrée.

Références conceptuelles examinées dans la recherche précédente :
- SAP ISA-M : stratégie, architecture de plateforme, bonnes pratiques, gouvernance
  et qualité ; Integration Assessment : une partie de cette démarche outillée,
  notamment la qualification et les choix technologiques.
  https://github.com/SAP-docs/btp-integration-suite/tree/main/docs/ISuite_Integration_Assessment
- ADR : conservation des choix et de leurs raisons. https://adr.github.io/
- Enterprise Integration Patterns : vocabulaire de médiation.
  https://www.enterpriseintegrationpatterns.com/patterns/messaging/
- OpenAPI et AsyncAPI : contrats d’interactions. https://spec.openapis.org/
  https://www.asyncapi.com/docs/reference/specification/latest
- W3C PROV : référence conceptuelle de provenance. https://www.w3.org/TR/prov-overview/

Les schémas de ce dépôt sont propres à la présente implémentation. Ils ne prétendent
pas être conformes à PROV, TOGAF ou ISA-M et ne contiennent pas le code d’un outil SAP.
L’examen de ces références pendant la comparaison ne prouve pas qu’elles ont servi
de source au General Design original. Le texte intégral de ce dernier n’a pas été
retrouvé ; aucune conclusion exhaustive sur sa provenance textuelle n’est possible.
Le dépôt ne doit pas être présenté comme une implémentation officielle d’ISA-M.
La contribution à évaluer est la cohérence opérationnelle des contrats, snapshots,
contrôles, arbitrages et impacts dans un projet transférable. Les essais réalisés
ne qualifient pas un transfert natif entre iPaaS.

L’[audit de provenance du 31 octobre 2026](provenance-audit.fr.md) précise les
recouvrements établis, les origines non vérifiées, les limites de comparaison et les
recommandations de réutilisation. Il remplace les raccourcis « ISA-M ne fait que du
choix technologique », « ISA-M fait tout » et « le General Design est un plagiat ».
