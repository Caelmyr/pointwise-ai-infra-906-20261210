from contextlib import contextmanager
import fcntl
import json
import os
from tempfile import NamedTemporaryFile

from .contracts import Ledger, decode


@contextmanager
def lock(shelf, writing):
    with shelf.open('a+b') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX if writing else fcntl.LOCK_SH)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)


def readout(shelf):
    try:
        book = shelf.open('r', encoding='utf-8')
    except FileNotFoundError:
        return Ledger()
    with book:
        return decode(json.load(book))


def rewrite(shelf, ledger):
    with NamedTemporaryFile(mode='w', encoding='utf-8', prefix='.edition-', dir=shelf.parent, delete=False) as handle:
        temporary = handle.name
        try:
            json.dump(ledger.document(), handle, separators=(',', ':'), ensure_ascii=True, sort_keys=True)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        except BaseException:
            os.unlink(temporary)
            raise
    try:
        os.replace(temporary, shelf)
    except BaseException:
        os.unlink(temporary)
        raise
    parent = os.open(shelf.parent, os.O_RDONLY)
    try:
        os.fsync(parent)
    finally:
        os.close(parent)
