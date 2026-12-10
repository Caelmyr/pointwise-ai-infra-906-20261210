from collections import Counter


def align(reviews):
    if len(reviews) < 2:
        raise ValueError('comparison needs at least two rehearsal books')
    smallest = min(reviews, key=lambda entry: entry['completed']['reported'])
    overlap = None
    cross_count = 0
    sums = 0
    for item in reviews:
        finished = item['completed']
        passed = Counter({row['tick']: row['count'] for row in finished['times']})
        overlap = passed if overlap is None else overlap & passed
        cross_count += item['started']
        sums += finished['reported']
    first = reviews[0]['completed']['times']
    equal = all(first == item['completed']['times'] for item in reviews[1:])
    return {'same_finished_distribution': equal, 'matched_completed': sum(overlap.values()),
            'count_in_comparison': len(reviews), 'started': cross_count, 'observed_crossings': sums,
            'least_complete_book': {'track': smallest['track'], 'setting': smallest['setting'],
                                    'crossings': smallest['completed']['reported']},
            'common_gate_times': [{'tick': tick, 'count': count} for tick, count in sorted(overlap.items())]}


def omissions(review):
    counts = Counter(item['outcome'] for item in review)
    cancelled = counts['cancelled']
    windows = counts['window']
    included = counts['gate']
    if included == 0:
        coverage = {'defined': False, 'numerator': 0, 'denominator': 0}
    else:
        coverage = {'defined': True, 'numerator': included, 'denominator': included + windows}
    return {'excluded_from_completed_graph': windows + cancelled, 'window_records': windows,
            'not_begun': cancelled, 'gate_records': included, 'rehearsals_with_gate': coverage}
