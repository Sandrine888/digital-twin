"""运行 python app.py，在同一网站切换基础 / 进阶。无需安装依赖。"""
from argparse import ArgumentParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import json
import mimetypes
import sys
import webbrowser

from scheduler import Scheduler

ROOT = Path(__file__).resolve().parent
BASIC = ROOT / 'basic.html'
ENGINE = Scheduler()
SNAPSHOT = ROOT / 'baseline_plan.json'


def prepare_baseline():
    if SNAPSHOT.exists():
        locked = json.loads(SNAPSHOT.read_text(encoding='utf-8'))
        if locked['scenario_hash'] != ENGINE.fingerprint or locked['plan'] != ENGINE.baseline:
            raise ValueError('基线与当前场景不同；确认场景升级后运行 python app.py --prepare 更新基线。')
    else:
        write_baseline()


def write_baseline():
    SNAPSHOT.write_text(json.dumps({'scenario_hash': ENGINE.fingerprint,
                                   'source': 'A 多资源 v0.3；EDF deadline / priority / id；计算步长 5 min',
                                   'plan': ENGINE.baseline}, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


class Handler(BaseHTTPRequestHandler):
    def send_bytes(self, data, content_type, status=200):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, data, status=200):
        self.send_bytes(json.dumps(data, ensure_ascii=False).encode('utf-8'), 'application/json; charset=utf-8', status)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path in ('/api/round', '/api/batch'):
            try:
                seed = int(parse_qs(url.query).get('seed', [str(ENGINE.scenario['seed'])])[0])
                if url.path == '/api/batch':
                    if not 0 <= seed <= 4294967281:
                        raise ValueError('三轮比较的 seed 不能超过 4294967281')
                    runs = [ENGINE.run(seed + i * 7) for i in range(3)]
                    self.send_json({'runs': runs, 'seeds': [r['seed'] for r in runs]})
                else:
                    self.send_json(ENGINE.run(seed))
            except ValueError as exc:
                self.send_json({'error': str(exc)}, 400)
            except Exception:
                self.send_json({'error': '计算失败，请查看启动窗口中的错误信息。'}, 500)
                import traceback
                traceback.print_exc()
            return
        routes = {'/': ROOT / 'index.html', '/index.html': ROOT / 'index.html',
                  '/styles.css': ROOT / 'styles.css', '/app.js': ROOT / 'app.js',
                  '/basic': BASIC, '/baseline_plan.json': SNAPSHOT,
                  '/basic-resources.html': ROOT / '基础版_资源与任务清单.html',
                  '/advanced-resources.html': ROOT / '进阶版_资源与任务清单.html'}
        if url.path == '/favicon.ico':
            self.send_bytes(b'', 'image/x-icon', 204)
            return
        path = routes.get(url.path)
        if not path or not path.is_file():
            self.send_json({'error': '页面不存在'}, 404)
            return
        kind = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
        self.send_bytes(path.read_bytes(), kind + '; charset=utf-8')


def main():
    parser = ArgumentParser(description='Mini MRO Scheduler 基础 / 进阶统一网站')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true', help='启动时打开默认浏览器')
    parser.add_argument('--prepare', action='store_true', help='按当前 A 场景重新锁定基线后退出')
    args = parser.parse_args()
    if args.prepare:
        write_baseline()
        print('baseline_plan.json prepared')
        return
    prepare_baseline()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f'Mini MRO Scheduler: http://{args.host}:{args.port}', flush=True)
    print('Basic / advanced share this website. Press Ctrl+C to stop.', flush=True)
    if args.open:
        webbrowser.open(f'http://127.0.0.1:{args.port}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
