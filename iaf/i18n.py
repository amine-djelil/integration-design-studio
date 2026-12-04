"""Language of generated reports and user-facing engine text (v1.25).

English is the source language of the code. French comes from catalogue fragments
``iaf/i18n_fr/*.json`` (one per module family, merged at first use); a text absent from
the catalogue is shown in English.

Rules for code:

* write user-facing text in English and wrap it at **render time**: ``tr('Open questions')``;
* for text with values, translate the template, then format it:
  ``tr('{count} control(s) not addressed').format(count=n)`` — never translate an
  already formatted string;
* machine fields (codes, statuses, identifiers, JSON keys) are never translated.

The language is a context value: ``with language('fr'): render(result)``. The CLI sets it
from ``--lang`` (or ``IAF_LANG``); the web server from the ``X-IAF-Lang`` request header,
falling back to ``iaf app --lang``.
"""
import contextlib
import contextvars
import json
from pathlib import Path

from .model import fail

LANGS = ('en', 'fr')
_LANG = contextvars.ContextVar('iaf_language', default='en')
_FR = None
CATALOGUE = Path(__file__).parent / 'i18n_fr'


def load_catalogue():
    """Merge every fragment; the same English text must not get two French translations."""
    merged, origin = {}, {}
    for path in sorted(CATALOGUE.glob('*.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict) or not all(isinstance(k, str) and isinstance(v, str) and v for k, v in data.items()):
            fail('I18N_CATALOGUE', 'Catalogue fragment must map English text to non-empty French text: ' + path.name)
        for english, french in data.items():
            if english in merged and merged[english] != french:
                fail('I18N_CATALOGUE', 'Conflicting French for the same English text in ' + origin[english] + ' and ' + path.name)
            merged[english] = french
            origin[english] = path.name
    return merged


def _catalogue():
    global _FR
    if _FR is None:
        _FR = load_catalogue()
    return _FR


def current():
    return _LANG.get()


def tr(text):
    if _LANG.get() == 'fr':
        return _catalogue().get(text, text)
    return text


@contextlib.contextmanager
def language(lang):
    if lang not in LANGS:
        fail('LANGUAGE_INVALID', 'Language must be en or fr')
    token = _LANG.set(lang)
    try:
        yield
    finally:
        _LANG.reset(token)
