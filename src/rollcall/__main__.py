import argparse
import json
from pathlib import Path
import sys

from .booth.examples import bench, demo, fuzz
from .booth.service import Booth
from .booth.web import StageDoor
from .handoff.contracts import CannotRelease


def main(argv=None):
    parser = argparse.ArgumentParser(prog='rollcall', description='Tour relay booth')
    parser.add_argument('--db', default='show-book.json')
    commands = parser.add_subparsers(dest='action', required=True)
    commands.add_parser('demo')
    measure = commands.add_parser('bench')
    measure.add_argument('--size', default=120, type=int)
    shuffle = commands.add_parser('fuzz')
    shuffle.add_argument('--seed', default=7, type=int)
    shuffle.add_argument('--rounds', default=25, type=int)
    serve = commands.add_parser('serve')
    serve.add_argument('--bind', default='127.0.0.1')
    serve.add_argument('--port', default=8080, type=int)
    placeholder = Booth('show-book.json')
    for operator in placeholder.access:
        action = commands.add_parser(operator)
        action.add_argument('document', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'serve':
            with StageDoor((args.bind, args.port), Booth(args.db)) as stage_door:
                stage_door.serve_forever()
            return 0
        if args.action == 'demo':
            output = demo(args.db)
        elif args.action == 'bench':
            output = bench(args.size)
        elif args.action == 'fuzz':
            output = fuzz(args.seed, args.rounds)
        else:
            output = Booth(args.db).execute(args.action, json.loads(args.document.read_bytes()))
    except CannotRelease as error:
        print(json.dumps({'reason': error.code, 'error': str(error)}), file=sys.stderr)
        return 2
    except (ValueError, OSError) as error:
        print(json.dumps({'error': str(error)}), file=sys.stderr)
        return 1
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
