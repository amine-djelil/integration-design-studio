[Version française](related-work.fr.md)

# Foundations and positioning

The repository formalises a tool-supported integration architecture methodology. It claims
neither the invention of patterns, ADRs, versioned contracts or human control,
nor an undemonstrated scientific originality.

Conceptual references examined in the previous research:
- SAP ISA-M: strategy, platform architecture, best practices, governance
  and quality; Integration Assessment: a tool-supported part of this approach,
  notably qualification and technology choices.
  https://github.com/SAP-docs/btp-integration-suite/tree/main/docs/ISuite_Integration_Assessment
- ADR: recording choices and their reasons. https://adr.github.io/
- Enterprise Integration Patterns: mediation vocabulary.
  https://www.enterpriseintegrationpatterns.com/patterns/messaging/
- OpenAPI and AsyncAPI: interaction contracts. https://spec.openapis.org/
  https://www.asyncapi.com/docs/reference/specification/latest
- W3C PROV: conceptual reference for provenance. https://www.w3.org/TR/prov-overview/

The schemas in this repository are specific to the present implementation. They do not claim
to conform to PROV, TOGAF or ISA-M and do not contain the code of any SAP tool.
Examining these references during the comparison does not prove that they served
as a source for the original General Design. The full text of the latter has not been
found; no exhaustive conclusion about its textual provenance is possible.
The repository must not be presented as an official implementation of ISA-M.
The contribution to be assessed is the operational consistency of contracts, snapshots,
controls, arbitrations and impacts in a transferable project. The trials performed
do not qualify a native transfer between iPaaS.

The [provenance audit of 31 October 2026](provenance-audit.md) details the
established overlaps, unverified origins, comparison limits and
reuse recommendations. It replaces the shortcuts “ISA-M only does
technology selection”, “ISA-M does everything” and “the General Design is plagiarism”.
