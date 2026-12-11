"""Serve the physical press's interfaces on the local bench network."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from urllib.parse import urlsplit
from relieflab.bed.service import Bed
from relieflab.edition.service import Editions
from relieflab.estimate.service import Estimate
from relieflab.store import Stop,encode,name


INTERFACES = ('GET /healthz','GET /routes','GET /tapes/{edition}','GET /model/{edition}',
              'GET /bed/{edition}','GET /receipt/{edition}/{ticket}','POST /press','POST /witness')


class HTTP(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_json(self, status, record):
        raw = (encode(record)+'\n').encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        route,*segments = urlsplit(self.path).path.strip('/').split('/')
        home = self.server.home
        bed = Bed(home)
        options = {('healthz',0):lambda:{'status':'ok'},('routes',0):lambda:{'routes':INTERFACES},
                   ('tapes',1):Editions(home).info,('model',1):Estimate(home).fit,
                   ('bed',1):bed.status,('receipt',2):bed.receipt}
        handler = options.get((route,len(segments)))
        if handler is None:
            self.send_json(404,{'error':'unknown bench route'})
            return
        try:
            self.send_json(200,handler(*[name(path) for path in segments]))
        except Stop as fault:
            self.send_json(422,{'error':str(fault)})

    def do_POST(self):
        bed = Bed(self.server.home)
        handler = {'/press':bed.press,'/witness':bed.witness}.get(urlsplit(self.path).path)
        if handler is None:
            self.send_json(404,{'error':'unknown bench route'})
            return
        try:
            size = int(self.headers.get('Content-Length',''))
            if not 1<=size<=16384:
                raise Stop('invalid body length')
            self.send_json(200,handler(json.loads(self.rfile.read(size))))
        except (ValueError,UnicodeError) as fault:
            self.send_json(422,{'error':str(fault)})


def make_server(home, address, port):
    server = ThreadingHTTPServer((address,port),HTTP)
    server.home = home
    return server


def serve(home,address,port):
    with make_server(home,address,port) as endpoint:
        print(encode({'port':endpoint.server_port}),flush=True)
        endpoint.serve_forever(poll_interval=.01)
