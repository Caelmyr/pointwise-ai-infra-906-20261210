from collections import defaultdict
from hashlib import blake2s
import json

from .contracts import decode, label, record
from .quality import annotations, inspect, locate_row
from .sheets import amend, sheets


def assess(body, current):
    rows, note = sheets(body)
    appended = amend(current, rows)
    return appended, note | {'added': len(appended), 'already_filed': len(rows) - len(appended),
                             'folio': stamp(rows)}


def stamp(rows):
    ordered = sorted(rows, key=lambda row: row['attempt'])
    payload = json.dumps(ordered, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode('ascii')
    return blake2s(payload, digest_size=16).hexdigest()


def selection(body, rows):
    raw = record(body)
    wanted = label(raw.get('track'), 'track'), label(raw.get('setting'), 'running setting')
    trials = [decode(row) for row in rows if (row['track'], row['setting']) == wanted]
    return wanted, sorted(trials, key=lambda item: item.attempt)


def register_list(rows):
    volumes = defaultdict(list)
    for row in rows:
        volumes[(row['track'], row['setting'])].append(row)
    findings = []
    for (track, setting), readings in sorted(volumes.items()):
        active = [item for item in readings if item['began'] is not None]
        findings.append({'track': track, 'setting': setting, 'filed': len(readings), 'started': len(active),
                         'cancelled': len(readings) - len(active), 'folio': stamp(readings),
                         'last_charted': max((row['ended'] for row in active), default=None)})
    return findings


def folio_check(body, on_file):
    body = record(body)
    requested = body.get('attempt')
    if requested is not None:
        entry = locate_row(on_file.values(), label(requested, 'attempt'))
        return {'rehearsal': entry, 'annotation': annotations(decode(entry))}
    return {'books': register_list(on_file.values()), 'capture_quality': inspect(map(decode, on_file.values()))}
