"""Builds the three SYNTHETIC decks of the interface inventory tests (ADR-038). Every name is fictional.

Needs python-pptx, for development only. The findings expected on each deck are written by hand in
tests/fixtures/interface_tables/*.expected.json: this script never writes them.

Usage: python tools/build_interface_decks.py [--output DIR]
"""
import argparse
import datetime as dt
import hashlib
import io
from pathlib import Path

from build_realistic_deck import stored_zip

TARGET = Path(__file__).resolve().parents[1] / 'tests' / 'fixtures' / 'interface_tables'
FIXED = dt.datetime(2026, 12, 22, 9, 0, 0)


class Deck:
    def __init__(self, title):
        from pptx import Presentation
        self.prs = Presentation()
        core = self.prs.core_properties
        core.title, core.author, core.last_modified_by = title, 'Fictional architect', 'Fictional architect'
        core.created = core.modified = core.last_printed = FIXED
        core.revision = 1

    def slide(self, title, text=None, rows=None, merges=(), hidden=False):
        """``rows``: lists of cell texts; ``merges``: (first row, first column, last row, last column), from 0."""
        from pptx.util import Inches
        slide = self.prs.slides.add_slide(self.prs.slide_layouts[5])
        slide.shapes.title.text = title
        if hidden:
            slide._element.set('show', '0')
        if text:
            slide.shapes.add_textbox(Inches(.5), Inches(1.4), Inches(9), Inches(1)).text_frame.text = text
        if not rows:
            return None
        table = slide.shapes.add_table(len(rows), len(rows[0]), Inches(.3), Inches(2.6), Inches(9.4), Inches(3)).table
        for r, row in enumerate(rows):
            for c, value in enumerate(row):
                table.cell(r, c).text = value
        for top, left, bottom, right in merges:
            table.cell(top, left).merge(table.cell(bottom, right))
        return table

    def save(self, path):
        buffer = io.BytesIO()
        self.prs.save(buffer)
        Path(path).write_bytes(stored_zip(buffer.getvalue()))
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def strike(run):
    run._r.get_or_add_rPr().set('strike', 'sngStrike')


def english(path):
    deck = Deck('REQ-0001 (SYNTHETIC)')
    head = ['ID', 'Source', 'Target', 'Object', 'Direction', 'Pattern', 'Transport', 'Volume/day']
    deck.slide('REQ-0001 - Warehouse provider onboarding',
               'Design review. 5 interfaces between ERP and the warehouse provider.')
    deck.slide('Business need', 'The provider receives delivery orders and returns shipment confirmations. '
                                'Go-live planned in June.')
    table = deck.slide('Interface list', rows=[
        head,
        ['IF-01', 'ERP', 'WMS', 'Delivery order', 'Outbound', 'Event then API', 'Kafka + REST', '12000'],
        ['IF-02', 'WMS', 'ERP', 'Shipment confirmation', 'Inbound', 'Synchronous API', 'REST', ''],
        ['IF-03', 'WMS', 'ERP', 'Stock snapshot', 'Outbound', 'File', 'SFTP', '1'],
        ['IF-04', 'ERP', 'WMS', 'Material master', 'Outbound', 'Event then API', 'Kafka + REST', '300'],
        ['IF-05', 'ERP', 'WMS', 'Customer returns', 'Outbound', 'Event then API', 'Kafka + REST', '50']])
    for cell in table.rows[5].cells:
        strike(cell.text_frame.paragraphs[0].runs[0])
    deck.slide('Flow IF-02', 'The provider posts the shipment confirmation as a file on SFTP every 10 minutes.')
    deck.slide('Security', 'API key sent in the URL. Owner: to be defined.')
    deck.slide('Interface list (backup)', rows=[
        head, ['IF-01', 'ERP', 'WMS', 'Delivery order', 'Outbound', 'Event then API', 'Kafka + REST', '1200']])
    return deck.save(path)


def french(path):
    deck = Deck('REQ-0002 (SYNTHETIC)')
    head = ['Réf.', 'Émetteur', 'Destinataire', 'Objet métier', 'Sens', 'Mode d’échange', 'Protocole', 'Volume/jour']
    deck.slide('REQ-0002 - Raccordement du site marchand', 'Revue de conception. 8 interfaces entre le PGI et ses canaux.')
    # A merged title above the table, a header on two rows, one source and one target cell for three rows.
    deck.slide('Liste des interfaces', rows=[
        ['Interfaces du périmètre'] + [''] * 7,
        ['Réf.', 'Acteurs', '', 'Objet métier', 'Sens', 'Technique', '', 'Volume/jour'],
        ['', 'Émetteur', 'Destinataire', '', '', 'Mode d’échange', 'Protocole', ''],
        ['F-01', 'PGI', 'Site web', 'Catalogue articles', 'Sortant', 'Événement', 'Kafka', '12 000'],
        ['F-02', '', '', 'Prix', 'Sortant', 'Fichier', 'SFTP', '500'],
        ['F-03', '', '', 'Stock disponible', 'Entrant', 'Événement', 'Kafka', '8 000'],
        ['F-04', 'Site web', 'PGI', 'Commandes', 'Entrant', 'API synchrone', 'REST', '']],
        merges=[(0, 0, 0, 7), (1, 0, 2, 0), (1, 1, 1, 2), (1, 3, 2, 3), (1, 4, 2, 4), (1, 5, 1, 6), (1, 7, 2, 7),
                (3, 1, 5, 1), (3, 2, 5, 2)])
    table = deck.slide('Liste des interfaces (suite)', rows=[
        head,
        ['F-05', 'PGI', 'Site web', 'Statut de commande', 'Sortant', 'Événement', 'Kafka', '3 000'],
        ['F-06', 'Site web', 'Outil d’enquête', 'Avis clients', 'Sortant', 'API synchrone', 'REST', '40'],
        ['F-07', 'Site web', 'PGI', 'Retours ', 'Entrant', 'Fichier', 'SFTP', '20'],
        ['F-02', 'PGI', 'Site web', 'Prix', 'Sortant', 'Fichier', 'SFTP', '500']])
    run = table.cell(3, 3).text_frame.paragraphs[0].add_run()
    run.text = 'et avoirs'
    strike(run)
    deck.slide('Ancienne liste', hidden=True, rows=[
        head,
        ['F-01', 'PGI', 'Site web', 'Catalogue articles', 'Sortant', 'Fichier', 'SFTP', '9 000'],
        ['F-08', 'PGI', 'Site web', 'Promotions', 'Sortant', 'Fichier', 'SFTP', '10']])
    deck.slide('Contacts', rows=[['Équipe', 'Contact'], ['Intégration', 'À désigner'], ['Site web', 'À désigner']])
    deck.slide('Volumes à retenir', rows=[
        ['Réf.', 'Émetteur', 'Destinataire', 'Volume/jour'],
        ['F-01', 'PGI', 'Site web', '12000'],
        ['F-05', 'PGI', 'site web', '3 000']])
    return deck.save(path)


def counter_case(path):
    """Common table shapes the first two decks do not hold."""
    deck = Deck('REQ-0003 (SYNTHETIC)')
    head = ['Flow name', 'Interface ID', 'From', 'To', 'Business object', 'Direction', 'Integration pattern',
            'API / Protocol', 'Peak volume']
    deck.slide('A - Main list', 'The scope covers 4 new interfaces.', rows=[
        head,
        ['Orders', 'INT-01', 'ERP', 'CRM', 'Order', 'ERP to CRM', 'Event', 'REST', '12,000'],
        ['Prices', 'INT-02', 'ERP', 'CRM', 'Price', 'Outbound', 'Event', 'REST', 'TBD'],
        ['Returns', 'INT-03', 'CRM', 'ERP (S4)', 'Return', 'Inbound', 'API', 'REST', '40']])
    deck.slide('B - Volumes recap', rows=[
        head,
        ['Orders', 'INT-01', 'ERP', 'CRM', 'Order', 'ERP to CRM', 'Event', 'REST', '12000'],
        ['Prices', 'INT-02', 'ERP', 'CRM', 'Price', 'Outbound', 'Event', 'REST', 'TBD'],
        ['Returns', 'INT-03', 'CRM', 'ERP', 'Return', 'Inbound', 'API', 'REST', '40 / day']])
    deck.slide('C - One interface on two rows', merges=[(1, 0, 2, 0)], rows=[
        ['ID', 'Source', 'Target', 'Object', 'Direction', 'Operation'],
        ['INT-10', 'ERP', 'WMS', 'Delivery', 'Outbound', 'Create'],
        ['', 'ERP', 'WMS', 'Delivery', 'Outbound', 'Update'],
        ['INT-11', 'WMS', 'ERP', 'Stock', 'Outbound', 'Create']])
    deck.slide('D - Glossary (not a list)', rows=[
        ['Code', 'Source'], ['WMS', 'Warehouse handbook'], ['CRM', 'Sales handbook']])
    return deck.save(path)


DECKS = {'req-0001-en.pptx': english, 'req-0002-fr.pptx': french, 'req-0003-en.pptx': counter_case}

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--output', type=Path, default=TARGET)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, make in DECKS.items():
        print(name, make(args.output / name))
