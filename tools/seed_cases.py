"""Create an editable synthetic Studio gallery; no decisions, network or real data."""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from iaf.pilot import Pilot
from iaf.model import read_json
from iaf.store import atomic_json


def seed(output):
    output=Path(output).resolve()
    if output.exists():raise ValueError('Use a new directory for the synthetic gallery')
    app=Pilot(output,demonstration=True);rows=[]
    for file in sorted((ROOT/'evaluation/cases').glob('*.json')):
        case=read_json(file);record=app.create(case['input'])
        if not record['ready_for_review'] or record['decisions']:raise AssertionError(case['id'])
        rows.append({'case':case['id'],'project':record['id'],'title':case['title']})
    atomic_json(output/'gallery.json',{'classification':'synthetic','decisions':'NOT_RECORDED','cases':rows})
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True)
    print(seed(parser.parse_args().output))
