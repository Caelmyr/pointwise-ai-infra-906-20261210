from dataclasses import dataclass

from ..trials.contracts import tick


@dataclass(slots=True)
class Hist:
    frequencies: dict
    low: int | None = None
    high: int | None = None
    total: int = 0
    ticks: int = 0

    def include(self, sample):
        self.total += 1
        self.ticks += sample
        self.low = sample if self.low is None else min(self.low, sample)
        self.high = sample if self.high is None else max(self.high, sample)
        self.frequencies[sample] = self.frequencies.get(sample, 0) + 1

    def count_at(self, beat):
        return sum(amount for duration, amount in self.frequencies.items() if duration <= beat)

    def quantile(self, numerator, denominator):
        if not self.total:
            return None
        rank = (self.total * numerator + denominator - 1) // denominator
        for duration, count in sorted(self.frequencies.items()):
            rank -= count
            if rank <= 0:
                return duration
        raise AssertionError('incomplete crossing histogram')


def query_ticks(body):
    marks = body.get('ticks', [])
    if not isinstance(marks, list) or len(marks) > 64:
        raise ValueError('ticks needs a list of at most 64 readings')
    return sorted({tick(value, 'query tick') for value in marks})
