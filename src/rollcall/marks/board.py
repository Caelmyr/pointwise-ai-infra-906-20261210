from collections import Counter


def qualified(card, cue):
    if cue.run != card.run:
        raise ValueError('mark belongs to another showing')
    needed = card.attendant if cue.kind == 'gate' else card.stage
    if cue.source != needed:
        raise ValueError('this booth does not control the mark')


def board(run, entries):
    order = sorted(entries, key=lambda item: (item['beat'], item['note']))
    types = Counter(item['kind'] for item in order)
    clocks = [item['beat'] for item in order if item['kind'] == 'clock']
    stops = [item for item in order if item['kind'] == 'halt']
    return {'run': run, 'marks': order, 'counts': dict(sorted(types.items())),
            'last_clock_mark': max(clocks, default=None), 'halt_reason': stops[0]['reason'] if stops else None}


def mark_witness(run, reference, messages):
    cue = messages.get(run, {}).get(reference)
    if cue is not None:
        return cue
    if any(reference in items for other, items in messages.items() if other != run):
        raise ValueError('witness belongs to another showing')
    raise ValueError('witness mark is not on file')
