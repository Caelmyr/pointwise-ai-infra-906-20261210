from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json

from ..handoff.contracts import CannotRelease


class StageDoor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, where, booth):
        self.booth = booth
        super().__init__(where, Receiver)


class Receiver(BaseHTTPRequestHandler):
    def deliver(self, code, data):
        payload = json.dumps(data, ensure_ascii=True, separators=(',', ':')).encode('ascii')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == '/healthz':
            self.deliver(HTTPStatus.OK, {'status': 'ok', 'service': 'tour-cue-booth'})
        elif self.path == '/routes':
            self.deliver(HTTPStatus.OK, {'post': ['/api/' + route for route in self.server.booth.access]})
        else:
            self.deliver(HTTPStatus.NOT_FOUND, {'error': 'no such booth window'})

    def do_POST(self):
        path = self.path.removeprefix('/api/')
        if not self.path.startswith('/api/') or path not in self.server.booth.access:
            self.deliver(HTTPStatus.NOT_FOUND, {'error': 'no such booth window'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 850_000:
                raise ValueError('request needs a bounded JSON document')
            payload = self.rfile.read(length)
            answer = self.server.booth.execute(path, json.loads(payload))
        except CannotRelease as error:
            self.deliver(HTTPStatus.CONFLICT, {'error': str(error), 'reason': error.code})
        except ValueError as error:
            self.deliver(HTTPStatus.BAD_REQUEST, {'error': str(error)})
        else:
            self.deliver(HTTPStatus.OK, answer)
