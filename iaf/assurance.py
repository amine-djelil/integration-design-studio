"""One scope statement for every review deliverable (audit finding T-C01).

IAF checks the consistency and traceability of declarations; it does not assess whether an
architecture is good. Each human-facing report repeats this in the same words, right under
its title, so that no excerpt of a report can be read as an architecture judgement.

``SCOPE_NOTICE`` is the English source text; reports call ``scope_notice()`` at render time
to get it in the current language (v1.25)."""
from .i18n import tr

SCOPE_NOTICE = ("> **Scope of this document.** IAF checks the consistency and traceability of declarations "
                "(quotations, fingerprints, declared criteria and rules). It makes no architecture judgement: "
                "ratings are the author's and no approval follows from them.")

# Kept for compatibility with v1.24 callers: the English text is now SCOPE_NOTICE itself.
SCOPE_NOTICE_EN = SCOPE_NOTICE


def scope_notice():
    """The scope notice in the current report language."""
    return tr(SCOPE_NOTICE)
