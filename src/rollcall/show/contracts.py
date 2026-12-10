from dataclasses import asdict, dataclass

from ..trials.contracts import label, record, tick


@dataclass(frozen=True, slots=True)
class Card:
    run: str
    track: str
    setting: str
    attendant: str
    stage: str
    deadline: int

    def document(self):
        return asdict(self)


def card(body):
    raw = record(body)
    return Card(label(raw.get('run'), 'showing'), label(raw.get('track'), 'track'),
                label(raw.get('setting'), 'running setting'), label(raw.get('attendant'), 'stage attendant'),
                label(raw.get('stage'), 'stage'), tick(raw.get('deadline', 60), 'stage deadline', 1))


@dataclass(slots=True)
class Showing:
    file: Card
    clock: int = 0
    halted: int | None = None
    gate: int | None = None
    opening: int = 0
    notes: int = 0

    @property
    def open(self):
        return self.halted is None

    @property
    def elapsed(self):
        return self.clock - self.opening
