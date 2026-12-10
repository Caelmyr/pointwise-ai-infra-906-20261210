from dataclasses import asdict, dataclass

from ..trials.contracts import label, record, tick


KINDS = ('clock', 'gate', 'halt')


@dataclass(frozen=True, slots=True)
class Cue:
    run: str
    note: str
    beat: int
    kind: str
    source: str
    reason: str | None

    def describe(self):
        return asdict(self)


def read(raw):
    body = record(raw)
    kind = body.get('kind')
    if kind not in KINDS:
        raise ValueError('mark kind must be clock, gate or halt')
    reason = body.get('reason')
    if kind == 'halt':
        reason = label(reason, 'halt reason')
    elif reason is not None:
        raise ValueError('only stop marks have a reason')
    return Cue(label(body.get('run'), 'marked showing'), label(body.get('note'), 'mark label'),
               tick(body.get('beat'), 'mark tick'), kind, label(body.get('source'), 'mark source'), reason)
