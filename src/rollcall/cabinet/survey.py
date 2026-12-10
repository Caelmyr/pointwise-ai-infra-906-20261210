from collections import Counter
from hashlib import sha256
import json


def fingerprint(sheet, run):
    written = {key: row for key, row in sheet.notices.items() if row['run'] == run}
    released = {key: sheet.receipts[key] for key in written if key in sheet.receipts}
    evidence = sheet.marks.get(run, {})
    strip = {'show': sheet.shows[run], 'marks': evidence, 'notices': written, 'receipts': released}
    encoded = json.dumps(strip, sort_keys=True, separators=(',', ':')).encode('ascii')
    return sha256(encoded).hexdigest(), strip


def accounting(sheet):
    states = Counter()
    for run in sheet.shows:
        marks = sheet.marks.get(run, {})
        states['stopped'] += any(row['kind'] == 'halt' for row in marks.values())
        states['passed_gate'] += any(row['kind'] == 'gate' for row in marks.values())
        states['without_marks'] += not marks
    return dict(states)


def verify_links(volume):
    broken = []
    for run, group in volume.marks.items():
        if run not in volume.shows:
            broken.append({'run': run, 'state': 'orphan-marks'})
        for identifier, row in group.items():
            if row['run'] != run or row['note'] != identifier:
                broken.append({'run': run, 'note': identifier, 'state': 'mark-identity'})
    for order, source in volume.notices.items():
        if source['run'] not in volume.shows:
            broken.append({'order': order, 'state': 'notice-missing-show'})
    for order, receipt in volume.receipts.items():
        saved = volume.notices.get(order)
        if saved is None or saved['run'] != receipt['run']:
            broken.append({'order': order, 'state': 'receipt-missing-notice'})
        elif receipt['evidence'] not in volume.marks.get(receipt['run'], {}):
            broken.append({'order': order, 'state': 'receipt-missing-witness'})
    return broken


def filed_sources(sheet):
    sources = Counter()
    for marks in sheet.marks.values():
        for evidence in marks.values():
            sources[evidence['source']] += 1
    reason = Counter()
    for cached in sheet.receipts.values():
        reason[cached['evidence_type']] += 1
    return {'mark_sources': dict(sorted(sources.items())), 'released_from': dict(sorted(reason.items()))}
