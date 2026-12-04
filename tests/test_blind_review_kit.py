"""Lot 7 / T-C11: the blind review kit is complete, deterministic and leaks no expectation or IAF output."""
import io
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from iaf.architecture_benchmark import FIELDS, evaluate_corpus, neutral_option_ids
from iaf.expert_campaign import UNPINNED, blank_record, check_blind_submission, iaf_results, kit_date
from iaf.expert_metrics import iaf_items
from iaf.model import FrameworkError, digest, read_json
from tools.make_blind_review_kit import build

BENCH = ROOT / 'examples/architecture_benchmark'
MANIFEST = BENCH / 'manifest.json'
# Generic words that are also legitimate input vocabulary (e.g. 'count' is the divergence selector).
GENERIC = {'count', 'status', 'finding', 'applicability', 'lifecycle'}


def kit_texts(path):
    """Every text in the ZIP, including the XML parts of the nested PPTX files."""
    texts = {}
    with ZipFile(path) as z:
        for name in z.namelist():
            data = z.read(name)
            if name.endswith('.pptx'):
                with ZipFile(io.BytesIO(data)) as inner:
                    for part in inner.namelist():
                        texts[name + '!' + part] = inner.read(part).decode('utf-8', 'replace')
            else:
                texts[name] = data.decode('utf-8')
    return texts


class BlindReviewKitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.manifest = read_json(MANIFEST)
        cls.zip = Path(cls.tmp.name) / 'kit.zip'
        cls.info = build(MANIFEST, cls.zip)
        cls.texts = kit_texts(cls.zip)
        cls.results = iaf_results(cls.manifest, BENCH)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def forbidden_values(self):
        """Every expected value, selector and rationale of the manifest, every non-source input pin,
        every IAF result digest and every IAF item key/detail."""
        values = set()
        for case in self.manifest['cases']:
            for e in case['expectations']:
                if isinstance(e['equals'], str):
                    values.add(e['equals'])
                values.add(e['selector'])
                values.add(e['rationale'])
            for name in ('assessment.json', 'decision.json', 'organization-context.json'):
                values.add(case['inputs'][name])
        for row in evaluate_corpus(self.manifest, BENCH)['cases']:
            values.add(row['result_sha256'])
        for entry in self.results.values():
            values.add(digest(entry['result']))
            for key, item in iaf_items(entry['result']).items():
                values.add(key)
                values.add(str(item['detail']))
        return values - GENERIC

    def leaks(self, texts):
        found = {}
        for value in self.forbidden_values():
            for name, text in texts.items():
                if value in text:
                    found.setdefault(value, []).append(name)
        words = (set().union(*FIELDS.values()) - GENERIC) | {
            'risky', 'guarded', 'proposed_option', 'expectations', 'synthetic_matches', 'software_check',
            'Maintainer-authored', 'unfavorable', 'favorable', 'evidence_bindings', 'reference_controls'}
        for word in words:
            pattern = re.compile(r'\b' + re.escape(word) + r'\b')
            for name, text in texts.items():
                if pattern.search(text):
                    found.setdefault(word, []).append(name)
        for name, text in texts.items():
            if re.search(r'"assessments?"\s*:', text):
                found.setdefault('assessment key', []).append(name)
        return found

    def test_zip_never_contains_expectations_scores_ratings_or_iaf_outputs(self):
        self.assertGreater(len(self.forbidden_values()), 100)
        self.assertEqual(self.leaks(self.texts), {})

    def test_leak_check_is_not_vacuous(self):
        key = sorted(iaf_items(self.results['event-fanout']['result']))[0]
        for planted in ('POTENTIAL_MANDATORY_CONFLICT', key, digest(self.results['event-fanout']['result']),
                        '"assessment": "uncertain"', 'option risky'):
            texts = dict(self.texts)
            texts['START-HERE.md'] += planted
            self.assertIn('START-HERE.md', [n for names in self.leaks(texts).values() for n in names], planted)

    def test_zip_omits_answer_key_files(self):
        names = [n for n in self.texts if '!' not in n]
        for banned in ('manifest.json', 'assessment.json', 'decision.json', 'organization-context.json',
                       'result.json', 'BENCHMARK-REPORT.md', 'OPTION-KEY.json'):
            self.assertFalse(any(n.endswith(banned) for n in names), banned)

    def test_kit_is_complete_for_a_busy_reviewer(self):
        names = set(n.split('!')[0] for n in self.texts)
        for required in ('START-HERE.md', 'START-HERE.fr.md', 'EXPERT-REVIEW-FORM.md', 'EXPERT-REVIEW-FORM.fr.md',
                         'EXPERT-BRIEFS.json', 'organization-pack.json', 'sources/fictional-policy-register.md', 'SHA256SUMS.txt'):
            self.assertIn(required, names)
        cases = [c['id'] for c in self.manifest['cases']]
        self.assertEqual(sum(n.endswith('/source.pptx') for n in names), len(cases))
        for slot in ('R1', 'R2', 'R3'):
            for case in cases:
                self.assertIn(f'returns/{slot}/{case}.record.json', names)
        start = self.texts['START-HERE.md']
        for needle in ('SYNTHETIC'.lower(), 'minutes', '[DEADLINE', '[Your name', 'ANONYMOUS', 'NAMED',
                       'withdraw', 'Do not look at', 'two independent reviews', 'independence_declared'):
            self.assertIn(needle, start if needle != 'SYNTHETIC'.lower() else start.lower())
        self.assertNotIn('$', start)
        self.assertNotIn('$', self.texts['START-HERE.fr.md'])
        self.assertIn('Tout est synthétique', self.texts['START-HERE.fr.md'])
        self.assertIn('Formulaire de revue indépendante', self.texts['EXPERT-REVIEW-FORM.fr.md'])
        self.assertIn('Independent review form', self.texts['EXPERT-REVIEW-FORM.md'])
        sums = self.texts['SHA256SUMS.txt']
        self.assertEqual(len(sums.strip().splitlines()) - 1, len(names) - 1)

    def test_blank_records_match_the_expert_metrics_schema_but_refuse_placeholders(self):
        briefs = json.loads(self.texts['EXPERT-BRIEFS.json'])
        options = {row['case_id']: [a['id'] for a in row['alternatives']] for row in briefs['cases']}
        for case, ids in options.items():
            record = json.loads(self.texts[f'returns/R2/{case}.record.json'])
            self.assertEqual(record, blank_record(case, 'R2', ids))
            self.assertEqual(record['result_sha256'], UNPINNED)
            self.assertEqual(record['iaf_item_judgements'], [])
            with self.assertRaises(FrameworkError):
                check_blind_submission(record, case, ids)

    def test_option_labels_are_neutral_and_not_a_constant_mapping(self):
        mappings = [neutral_option_ids(c['id'], ['risky', 'guarded'])['risky'] for c in self.manifest['cases']]
        self.assertEqual(set(mappings), {'option-a', 'option-b'})
        briefs = json.loads(self.texts['EXPERT-BRIEFS.json'])
        for row in briefs['cases']:
            self.assertEqual([a['id'] for a in row['alternatives']], ['option-a', 'option-b'])
            self.assertEqual([o['option_id'] for o in row['organization_context']['options']], ['option-a', 'option-b'])

    def test_decks_carry_fictional_metadata_and_option_titles_do_not_judge(self):
        """No python-pptx template author/description, and no judging words in the option titles."""
        for name, text in self.texts.items():
            for leftover in ('Steve Canny', 'python-pptx', 'Microsoft Macintosh PowerPoint'):
                self.assertNotIn(leftover, text, name)
            if name.endswith('!docProps/core.xml'):
                self.assertIn('<cp:lastModifiedBy>IAF synthetic benchmark</cp:lastModifiedBy>', text)
                self.assertIn('<dc:creator>IAF synthetic benchmark</dc:creator>', text)
                self.assertIn('<cp:revision>1</cp:revision>', text)
        judging = re.compile(r'\b(masquerad\w*|uncontrolled|governed|durable|safe|unsafe|autonomous|'
                             r'best|bad|good|treating|explicit|proper\w*|wrong\w*)\b', re.I)
        for row in json.loads(self.texts['EXPERT-BRIEFS.json'])['cases']:
            for alternative in row['alternatives']:
                self.assertIsNone(judging.search(alternative['title'] + ' ' + alternative['description']), alternative)

    def test_zip_is_deterministic_and_dated_from_the_inputs(self):
        again = Path(self.tmp.name) / 'again.zip'
        info = build(MANIFEST, again)
        self.assertEqual(again.read_bytes(), self.zip.read_bytes())
        self.assertEqual(info['sha256'], self.info['sha256'])
        stamp = kit_date(self.manifest, BENCH)
        with ZipFile(self.zip) as z:
            self.assertEqual({i.date_time for i in z.infolist()}, {stamp})
        latest = max(read_json(BENCH / c['directory'] / 'organization-context.json')['as_of'] for c in self.manifest['cases'])
        self.assertEqual(info['entry_date'], latest)
        with self.assertRaises(FrameworkError):
            build(MANIFEST, again)

    def test_deadline_contact_and_slots_are_parameters(self):
        target = Path(self.tmp.name) / 'custom.zip'
        build(MANIFEST, target, reviewer_slots=2, deadline='2026-12-15', contact='[maintainer]')
        texts = kit_texts(target)
        self.assertIn('2026-12-15', texts['START-HERE.md'])
        self.assertFalse(any(n.startswith('returns/R3/') for n in texts))
        with self.assertRaises(FrameworkError):
            build(MANIFEST, Path(self.tmp.name) / 'bad.zip', reviewer_slots=0)


if __name__ == '__main__':
    unittest.main()
