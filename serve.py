"""家长入口本地服务：gzip 压缩 + 正确 MIME，供公网隧道转发。
只监听 127.0.0.1，不对外直接暴露。
"""
import gzip
import os
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.abspath(__file__))
PORT = int(os.environ.get('PORT', '8765'))

TYPES = {
    '.html': 'text/html; charset=utf-8',
    '.js': 'application/javascript; charset=utf-8',
    '.json': 'application/json; charset=utf-8',
    '.webmanifest': 'application/manifest+json; charset=utf-8',
    '.svg': 'image/svg+xml',
    '.png': 'image/png',
}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def guess_type(self, path):
        ext = os.path.splitext(path)[1].lower()
        return TYPES.get(ext, super().guess_type(path))

    def send_head(self):
        """用压缩后的内容替换原始文件响应体。"""
        path = self.translate_path(self.path.split('?', 1)[0].split('#', 1)[0])
        if os.path.isdir(path):
            path = os.path.join(path, 'index.html')
        if not os.path.isfile(path):
            return super().send_head()
        try:
            with open(path, 'rb') as f:
                body = f.read()
        except OSError:
            return super().send_head()
        ext = os.path.splitext(path)[1].lower()
        ctype = TYPES.get(ext, self.guess_type(path))
        wants_gzip = 'gzip' in self.headers.get('Accept-Encoding', '')
        if wants_gzip and len(body) > 1024:
            body = gzip.compress(body, 6)
            self.send_response(200)
            self.send_header('Content-Type', ctype)
            self.send_header('Content-Encoding', 'gzip')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Vary', 'Accept-Encoding')
            self.end_headers()
            return _Body(body)
        self.send_response(200)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        return _Body(body)

    def log_message(self, fmt, *args):
        pass


class _Body:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def read(self, n=-1):
        if n is None or n < 0:
            n = len(self.data) - self.offset
        chunk = self.data[self.offset:self.offset + n]
        self.offset += len(chunk)
        return chunk

    def close(self):
        pass

    def __len__(self):
        return len(self.data)


if __name__ == '__main__':
    os.chdir(ROOT)
    srv = ThreadingHTTPServer(('127.0.0.1', PORT), Handler)
    print('serving', ROOT, 'on', PORT, flush=True)
    srv.serve_forever()
