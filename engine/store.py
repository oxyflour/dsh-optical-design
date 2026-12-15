"""Append-only SQLite design library, runs and reusable experiment notes."""
import sqlite3,json,uuid,datetime,pathlib,math
from contextlib import contextmanager
from model import canonical,digest,validate,geometry

def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
class Store:
    def __init__(self,path):
        self.path=str(path); pathlib.Path(path).parent.mkdir(parents=True,exist_ok=True)
        with self.connect() as c:
            c.executescript('''PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS designs(id TEXT PRIMARY KEY,parent_id TEXT REFERENCES designs(id),created TEXT NOT NULL,name TEXT NOT NULL,tag TEXT NOT NULL,hash TEXT NOT NULL,lens TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,design_id TEXT NOT NULL REFERENCES designs(id),created TEXT NOT NULL,kind TEXT NOT NULL,status TEXT NOT NULL,result TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS lessons(id TEXT PRIMARY KEY,run_id TEXT NOT NULL REFERENCES runs(id),created TEXT NOT NULL,text TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS runs_by_design ON runs(design_id,created);
            ''')
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON')
        try:
            with c: yield c
        finally: c.close()
    def seed(self,lens):
        validate(lens)
        with self.connect() as c: c.execute('INSERT OR IGNORE INTO designs VALUES(?,?,?,?,?,?,?)',('7p-seed',None,now(),lens['name'],'synthetic-seed',digest(lens),canonical(lens)))
    def add(self,lens,parent=None,tag='candidate'):
        validate(lens); id=uuid.uuid4().hex[:16]
        with self.connect() as c: c.execute('INSERT INTO designs VALUES(?,?,?,?,?,?,?)',(id,parent,now(),lens['name'],str(tag)[:200],digest(lens),canonical(lens)))
        return self.get(id)
    def get(self,id):
        with self.connect() as c: r=c.execute('SELECT * FROM designs WHERE id=?',(id,)).fetchone()
        if r is None: raise KeyError('unknown design: '+str(id))
        r=dict(r);r['lens']=json.loads(r['lens']);return r
    def list(self,query='',limit=100):
        with self.connect() as c:
            rows=c.execute('SELECT * FROM designs ORDER BY created DESC').fetchall()
        out=[]
        for r in rows:
            d=dict(r); l=json.loads(d.pop('lens'))
            if query.casefold() not in (d['name']+' '+d['tag']+' '+d['id']).casefold(): continue
            out.append({**d,'lens_count':len(l['surfaces'])//2,'ttl_mm':sum(s['thickness_mm'] for s in l['surfaces']),'fov_deg':l['fov_deg']})
        return out[:limit]
    def search(self,target,limit=10):
        from backends import ParaxialBackend
        matches=[]
        for row in self.list(limit=100000):
            lens=self.get(row['id'])['lens']
            try:
                if not geometry(lens)['valid']:continue
                m=ParaxialBackend().analyze(lens,{},'first_order'); f=m['efl_mm']
                if f<=0:continue
                score=2*abs(row['lens_count']-target['lens_count'])+abs(m['f_number']/target['f_number']-1)+abs(row['fov_deg']/target['fov_deg']-1)+abs((m['ttl_mm']/f)/(target['ttl_mm']/target['efl_mm'])-1)+abs((lens['image_height_mm']/f)/(target['image_height_mm']/target['efl_mm'])-1)
                matches.append({**row,'distance':score,'estimated_efl_mm':f,'estimated_f_number':m['f_number'],'ranking':'paraxial similarity, not MTF quality'})
            except (ValueError,ZeroDivisionError):continue
        return sorted(matches,key=lambda r:r['distance'])[:limit]
    def run(self,id,kind,status,result):
        rid=uuid.uuid4().hex[:16]
        with self.connect() as c:c.execute('INSERT INTO runs VALUES(?,?,?,?,?,?)',(rid,id,now(),kind,status,canonical(result)))
        return {'id':rid,'design_id':id,'kind':kind,'status':status,'result':result}
    def runs(self,id):
        self.get(id)
        with self.connect() as c: rows=c.execute('SELECT * FROM runs WHERE design_id=? ORDER BY created DESC LIMIT 100',(id,)).fetchall()
        return [{**dict(r),'result':json.loads(r['result'])} for r in rows]
    def lesson(self,run_id,text):
        if not isinstance(text,str) or not text.strip() or len(text)>10000:raise ValueError('lesson text must be 1..10000 characters')
        id=uuid.uuid4().hex[:16]
        with self.connect() as c:c.execute('INSERT INTO lessons VALUES(?,?,?,?)',(id,run_id,now(),text))
        return {'id':id,'run_id':run_id,'text':text,'status':'unreviewed hypothesis'}
    def lessons(self):
        with self.connect() as c: rows=c.execute('SELECT * FROM lessons ORDER BY created DESC LIMIT 200').fetchall()
        return [{**dict(r),'status':'unreviewed hypothesis'} for r in rows]
