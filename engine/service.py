"""Local authenticated service shared by the browser and DSH tools."""
import argparse, pathlib, os, json, threading, secrets, hmac, sys, copy, traceback
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit
from model import validate,patch,geometry,canonical,digest
from store import Store
from backends import analyze,availability,settings_normalize
from optimize import optimize
from gaps import build_gap
ROOT=pathlib.Path(__file__).resolve().parent.parent
TARGET=json.loads((ROOT/'examples/7p-target.json').read_text(encoding='utf8'))
LOCK=threading.Lock()
class App:
    def __init__(self,db):
        self.store=Store(db);self.store.seed(json.loads((ROOT/'examples/7p-seed.json').read_text(encoding='utf8')))
    def gap(self,id):
        d=self.store.get(id)
        return {**build_gap(d['lens'],TARGET,self.store.runs(id)),'design_id':id,'name':d['name']}
    def with_gaps(self,rows):
        out=[]
        for row in rows:
            try:
                d=self.store.get(row['id'])
                row={**row,'gap':build_gap(d['lens'],TARGET,self.store.runs(row['id']))['summary']}
            except Exception:
                row={**row,'gap':None}
            out.append(row)
        return out
    def call(self,op,p):
        s=self.store
        if op=='info':return {'target':TARGET,'backends':availability(),'database':s.path,'version':'0.1.0'}
        if op=='list':return self.with_gaps(s.list(str(p.get('query',''))))
        if op=='search':return self.with_gaps(s.search(TARGET,max(1,min(100,int(p.get('limit',10))))))
        if op=='get':return s.get(p['id'])
        if op=='gap':return self.gap(p['id'])
        if op=='runs':return s.runs(p['id'])
        if op=='lessons':return s.lessons()
        if op=='record_lesson':return s.lesson(p['run_id'],p['text'])
        if op=='import':return s.add(p['lens'],tag=p.get('tag','imported'))
        if op=='branch':
            parent=s.get(p['id']);l=patch(parent['lens'],p.get('changes',[]));l['name']=p.get('name',l['name']+' / branch');return s.add(l,parent['id'],p.get('tag','candidate'))
        if op=='geometry':return geometry(s.get(p['id'])['lens'])
        if op in ('analyze','optimize'):
            id=p['id']; d=s.get(id); lens=d['lens']; backend=p.get('backend','optiland');settings=settings_normalize(p.get('settings',{}));mode=p.get('mode','mtf')
            # Optiland backend choice is process-global; serialize computation. Library I/O remains responsive.
            with LOCK:
                try:
                    if op=='analyze':
                        mtf_fields=[t['field'] for t in TARGET['mtf']] if mode=='mtf' else None
                        result=analyze(lens,backend,settings,mode,mtf_fields);result['lens_hash']=d['hash'];return s.run(id,op,'ok',result)
                    new,result=optimize(lens,TARGET,backend,settings,mode,p['variables'],p.get('budget',24),method=p.get('method','auto'),starts=p.get('starts',16),steps=p.get('steps',60),seed=p.get('seed',12345));new['name']=p.get('name',lens['name']+' / optimized');child=s.add(new,id,'optimized-preview');result['child_id']=child['id'];result['lens_hash']=child['hash'];return s.run(child['id'],op,'ok',result)
                except Exception as e:
                    s.run(id,op,'error',{'message':str(e),'backend':backend,'mode':mode,'settings':settings,'lens_hash':d['hash']});raise
        raise ValueError('unknown operation '+str(op))

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--db',default=str(pathlib.Path.home()/'.dsh'/'optical-design'/'library.sqlite3'));ap.add_argument('--port',type=int,default=0);args=ap.parse_args()
    app=App(args.db);token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send_data(self,code,data,content_type='application/json; charset=utf-8'):
            self.send_response(code);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('X-Frame-Options','DENY');self.end_headers()
            try:self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError):pass
        def js(self,code,obj):self.send_data(code,canonical(obj).encode())
        def host_ok(self):return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
        def do_GET(self):
            if not self.host_ok():return self.js(403,{'error':'bad host'})
            path=urlsplit(self.path).path; files={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
            if path not in files:return self.js(404,{'error':'not found'})
            f,typ=files[path];self.send_data(200,(ROOT/'ui'/f).read_bytes(),typ)
        def do_POST(self):
            if not self.host_ok() or not hmac.compare_digest(self.headers.get('Authorization',''),'Bearer '+token):return self.js(403,{'error':'unauthorized'})
            if self.path!='/api':return self.js(404,{'error':'not found'})
            try:
                size=int(self.headers.get('Content-Length','0'))
                if not 1<=size<=2_000_000:raise ValueError('body size limit')
                body=json.loads(self.rfile.read(size));out=app.call(body['op'],body.get('args',{}));self.js(200,{'ok':True,'data':out})
            except (ValueError,KeyError,TypeError,RuntimeError,ArithmeticError) as e:self.js(400,{'ok':False,'error':str(e)})
            except Exception as e:traceback.print_exc(file=sys.stderr);self.js(500,{'ok':False,'error':str(e)})
    srv=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);print(json.dumps({'event':'ready','url':f'http://127.0.0.1:{srv.server_port}/','token':token}),flush=True)
    if os.environ.get('OPTICAL_PARENT_WATCH')=='1':
        def watch():
            # Parent closes stdin when exiting, including unexpected exit.
            # On Windows poll the pipe instead of parking in ReadFile: a
            # thread blocked on stdin deadlocks OpenBLAS initialization when
            # Optiland/scipy first loads in a request thread.
            if sys.platform=='win32':
                import ctypes, msvcrt, time
                kernel32=ctypes.windll.kernel32
                handle=ctypes.c_void_p(msvcrt.get_osfhandle(0))
                while kernel32.PeekNamedPipe(handle,None,0,None,None,None):
                    time.sleep(0.5)
            else:
                try:
                    while os.read(0,4096): pass
                except OSError: pass
            srv.shutdown()
        threading.Thread(target=watch,daemon=True).start()
    else:print(f'Workbench: http://127.0.0.1:{srv.server_port}/#token={token}',file=sys.stderr,flush=True)
    try:srv.serve_forever()
    except KeyboardInterrupt:pass
    finally:srv.server_close()
if __name__=='__main__':main()
