from collections import Counter


def divide(notices):
    stocks = {'fixed': [], 'observed': []}
    tally = Counter()
    staffed = Counter()
    for item in notices:
        ticket, assignment = item['notice'], item['dispatch']
        tally[item['state']] += 1
        if item['state'] != 'awaiting-mark':
            continue
        mode = ticket['mode']
        if mode == 'observed':
            staffed[assignment['standby_observer']] += 1
        row = {'order': ticket['order'], 'tour': ticket['tour'], 'run': ticket['run'], **assignment}
        stocks[mode].append(row)
    return {'fixed_calls': sorted(stocks['fixed'], key=lambda row: (row['calendar_tick'], row['run'], row['order'])),
            'observer_calls': sorted(stocks['observed'], key=lambda row: (row['standby_observer'], row['run'], row['order'])),
            'status_counts': dict(sorted(tally.items())), 'standby': dict(sorted(staffed.items())), 'escort_plan': escort_plan(stocks['fixed'] + stocks['observed'])}


def relay_card(notice, receipt):
    ready = receipt is not None
    return {'next_tour': notice.tour, 'released': ready, 'which_show': notice.run,
            'fixed_commitment': notice.due, 'actual_start': receipt['commence_tick'] if ready else None,
            'seen_by': notice.observer if notice.mode == 'observed' else None,
            'evidence_kind': receipt['evidence_type'] if ready else None}


def escort_plan(available):
    targets = {}
    for row in available:
        name = row['tour']
        entry = targets.setdefault(name, {'scheduled_ticks': [], 'observer_runs': [], 'open_orders': []})
        entry['open_orders'].append(row['order'])
        if row['calendar_tick'] is not None:
            entry['scheduled_ticks'].append(row['calendar_tick'])
        else:
            entry['observer_runs'].append(row['run'])
    return [{'tour': name, 'scheduled_ticks': sorted(plan['scheduled_ticks']),
             'observer_runs': sorted(set(plan['observer_runs'])), 'open_orders': sorted(plan['open_orders'])}
            for name, plan in sorted(targets.items())]
