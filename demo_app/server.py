"""
Writer Identification — interactive demo server (Python standard library only, no extra installs).

    venv/Scripts/python.exe demo_app/server.py          then open  http://localhost:8765

Endpoints
  GET  /                       the demo page (demo_app/static/)
  GET  /api/info               model, accuracy, patch rules, the 40 unseen test pages
  GET  /api/sample?page=AB/page_4    a dataset page (for the "add test pages" picker)
  GET  /api/thumb?page=AB/page_4     small preview of a dataset page
  POST /api/compare            {"a": {name, data}, "b": {name, data}} -> NDJSON: page a stages, page b stages
                               (..., embed), then {"stage": "compare", "data": similarity, threshold, decision ...}
  POST /api/process            {"name": ..., "data": <base64 image>}  ->  NDJSON stream:
                               one line per finished stage (upload, ink, grid, patches, preprocess, model, page),
                               then {"stage": "done"}; on failure {"stage": "error", "message": ...}
"""
import base64
import io
import json
import mimetypes
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PIL import Image

APP = Path(__file__).resolve().parent
STATIC = APP / 'static'
sys.path.insert(0, str(APP))
print('Loading the model, AlexNet and the dataset index (first start can take about a minute)...', flush=True)
import pipeline as pl                                       # noqa: E402

PORT = 8765
MAX_REQUEST = 45 * 1024 * 1024
_thumbs = {}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.0'

    def log_message(self, fmt, *args):
        if '/api/process' in (self.path or ''):
            sys.stderr.write('  %s\n' % (fmt % args))

    def _send(self, code, body, ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        if u.path == '/api/info':
            return self._send(200, pl.info())
        if u.path in ('/api/sample', '/api/thumb'):
            f = pl.sample_file(q.get('page', [''])[0])
            if f is None:
                return self._send(404, {'error': 'unknown page'})
            if u.path == '/api/sample':
                return self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or 'image/jpeg')
            if f not in _thumbs:
                im = Image.open(f).convert('RGB'); im.thumbnail((220, 300))
                buf = io.BytesIO(); im.save(buf, 'JPEG', quality=80); _thumbs[f] = buf.getvalue()
            return self._send(200, _thumbs[f], 'image/jpeg')
        path = (STATIC / (u.path.lstrip('/') or 'index.html')).resolve()
        if STATIC not in path.parents and path != STATIC / 'index.html' or not path.is_file():
            return self._send(404, b'not found', 'text/plain')
        return self._send(200, path.read_bytes(), mimetypes.guess_type(path.name)[0] or 'application/octet-stream')

    def do_POST(self):
        route = urlparse(self.path).path
        if route not in ('/api/process', '/api/compare'):
            return self._send(404, {'error': 'not found'})
        n = int(self.headers.get('Content-Length') or 0)
        if n <= 0 or n > MAX_REQUEST:
            return self._send(413, {'error': 'empty or too large request'})
        try:
            req = json.loads(self.rfile.read(n))
            dec = lambda d: (str(d.get('name', 'page'))[:200], base64.b64decode(d.get('data', '').split(',')[-1]))
            if route == '/api/compare':
                pages = {'a': dec(req['a']), 'b': dec(req['b'])}
            else:
                name, raw = dec(req)
        except Exception:
            return self._send(400, {'error': 'bad request'})

        self.send_response(200)
        self.send_header('Content-Type', 'application/x-ndjson')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()

        def emit(obj):
            self.wfile.write((json.dumps(obj) + '\n').encode())
            self.wfile.flush()

        if route == '/api/compare':
            keeps = {}
            try:
                for tag, (name, raw) in pages.items():
                    gen = pl.verify_page(name, raw)
                    try:
                        while True:
                            stage, data = next(gen)
                            emit({'page': tag, 'stage': stage, 'data': data})
                    except StopIteration as done:
                        keeps[tag] = done.value
                    except pl.PageError as e:
                        emit({'page': tag, 'stage': 'error', 'message': str(e)})
                if len(keeps) == 2:
                    emit({'stage': 'compare', 'data': pl.compare(keeps['a'], keeps['b'])})
                emit({'stage': 'done'})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except Exception as e:
                traceback.print_exc()
                try:
                    emit({'stage': 'error', 'message': f'Comparison failed: {type(e).__name__}: {e}'})
                except Exception:
                    pass
            return
        try:
            for stage, data in pl.process(name, raw):
                emit({'stage': stage, 'data': data})
            emit({'stage': 'done'})
        except pl.PageError as e:
            emit({'stage': 'error', 'message': str(e)})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:                                   # model / unexpected failure: report, keep serving
            traceback.print_exc()
            try:
                emit({'stage': 'error', 'message': f'Processing failed: {type(e).__name__}: {e}'})
            except Exception:
                pass


if __name__ == '__main__':
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    m = pl.BUNDLE['metrics']
    print(f"Ready on {pl.DEVICE}: {pl.BUNDLE['settings']}\n"
          f"  test pages {m['test_pages_correct_averaging']}/{m['test_pages']} (averaging), patches {m['test_patch_accuracy']:.1%}\n"
          f"  open http://localhost:{PORT}   (Ctrl+C to stop)", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
