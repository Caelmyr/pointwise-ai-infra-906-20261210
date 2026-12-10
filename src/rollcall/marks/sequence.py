from itertools import groupby


def segments(marks):
    measurements = []
    previous = None
    for beat, readings in groupby(marks, key=lambda row: row['beat']):
        rows = list(readings)
        signals = [row['note'] for row in rows]
        expected = sorted({row['kind'] for row in rows})
        distance = None if previous is None else beat - previous
        measurements.append({'tick': beat, 'delta_from_prior': distance, 'notes': signals, 'kinds': expected})
        previous = beat
    return measurements


def lap_desk(entries):
    if not entries:
        return {'coverage': 'none', 'first_tick': None, 'last_tick': None, 'between': None, 'evidence_types': []}
    start = entries[0]['beat']
    finish = entries[-1]['beat']
    return {'coverage': 'marked', 'first_tick': start, 'last_tick': finish, 'between': finish - start,
            'evidence_types': sorted({item['kind'] for item in entries})}


def during(ordered, start, finish, source):
    marks = []
    omitted = []
    for row in ordered:
        if not start <= row['beat'] <= finish:
            continue
        if source is not None and row['source'] != source:
            omitted.append(row['note'])
        else:
            marks.append(row)
    return marks, omitted


def source_register(marks):
    assigned = {}
    for mark in marks:
        source, beat = mark['source'], mark['beat']
        roster = assigned.setdefault(source, {'first': beat, 'last': beat, 'marks': 0, 'notes': []})
        roster['last'] = beat
        roster['marks'] += 1
        if mark['kind'] != 'clock':
            roster['notes'].append(mark['note'])
    return [{'source': source, **row} for source, row in sorted(assigned.items())]


def prior_marks(marks, current):
    previous = None
    following = None
    for row in sorted(marks, key=lambda mark: (mark['beat'], mark['note'])):
        if row['beat'] < current['beat']:
            previous = row['note']
        elif row['beat'] > current['beat']:
            following = row['note']
            break
    return {'last_prior': previous, 'first_following': following}
