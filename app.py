"""Local-only Woodyland Asset Inbox. No cloud services or paid calls."""
import base64, binascii, hashlib, json, os, sqlite3, uuid
from pathlib import Path
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from prl import ReferenceQA
from studio import StudioWorkspace
from execution import ManualExecution
ROOT=Path(__file__).resolve().parent
MAX=25*1024*1024
KINDS={'original','generated','documentary'}
RIGHTS={'unknown','internal','commercial'}
CATEGORIES={'Uncategorized','Product','Making','Experience','Made Together','World'}
def now(): return datetime.now(timezone.utc).isoformat()
def media_type(b):
    if b.startswith(b'\xff\xd8\xff'): return 'image/jpeg'
    if b.startswith(b'\x89PNG\r\n\x1a\n'): return 'image/png'
    if b[:4]==b'RIFF' and b[8:12]==b'WEBP': return 'image/webp'
    if len(b)>12 and b[4:8]==b'ftyp': return 'video/mp4' if b[8:12]!=b'qt  ' else 'video/quicktime'
    raise ValueError('Unsupported file: JPEG, PNG, WEBP or MP4/MOV only.')
def suggest(name):
    n=name.lower()
    for word,cat in [('wedding','Experience'),('event','Experience'),('workshop','Making'),('collab','Made Together'),('charm','Product'),('bead','Product'),('cutlery','Product')]:
        if word in n:return cat
    return 'Uncategorized'
class Store(ReferenceQA,StudioWorkspace,ManualExecution):
    def __init__(self,folder):
        self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True)
        self.db=self.folder/'studio.sqlite3'
        with self.connect() as c:
            c.execute('''CREATE TABLE IF NOT EXISTS assets(id TEXT PRIMARY KEY, sha TEXT UNIQUE, name TEXT, mime TEXT, size INTEGER, origin TEXT, permission TEXT, category TEXT, proposal TEXT, collection TEXT, notes TEXT, created TEXT, reviewed TEXT)''')
            c.execute('''CREATE TABLE IF NOT EXISTS refs(id TEXT PRIMARY KEY, family TEXT, variant TEXT, status TEXT, attachment TEXT, missing TEXT)''')
            c.execute('''CREATE TABLE IF NOT EXISTS evidence(ref_id TEXT, asset_id TEXT, view TEXT, PRIMARY KEY(ref_id,asset_id,view), FOREIGN KEY(ref_id) REFERENCES refs(id), FOREIGN KEY(asset_id) REFERENCES assets(id))''')
            c.execute("""CREATE TABLE IF NOT EXISTS proposals(
                id TEXT PRIMARY KEY, asset_id TEXT NOT NULL REFERENCES assets(id),
                revision INTEGER NOT NULL, provider TEXT NOT NULL, snapshot TEXT NOT NULL,
                status TEXT NOT NULL, decision TEXT, created TEXT NOT NULL, decided TEXT,
                UNIQUE(asset_id,revision))""")
            self.init_prl(c)
            self.init_workspace(c)
            self.init_execution(c)
            for row in [('PRL-BAG-001-V01','Woven cord bag charm','Brown cord, patterned knot','LIMITED','unknown','Full attached bag + clasp close-up'),('PRL-PHONE-001-V01','Metallic braided wrist charm','Grey flower tag, pink letters','LIMITED','unknown','Clean front + attached phone + clasp close-up')]:
                c.execute('INSERT OR IGNORE INTO refs VALUES(?,?,?,?,?,?)',row)
    def connect(self):
        c=sqlite3.connect(self.db);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');return c
    def assets(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM assets ORDER BY created DESC')]
    def refs(self):
        with self.connect() as c:
            out=[]
            for r in c.execute('SELECT * FROM refs ORDER BY id'):
                d=dict(r);d['registrations']=[json.loads(p['decision']) for p in c.execute("SELECT decision FROM proposals WHERE status='ACCEPTED'") if json.loads(p['decision']).get('reference_id')==r['id']];d['evidence']=[dict(x) for x in c.execute('SELECT e.*,a.name FROM evidence e JOIN assets a ON a.id=e.asset_id WHERE ref_id=?',(r['id'],))];d['studio_issues'],d['studio_version']=self._ready(c,r['id'],'studio');out.append(d)
            return out
    def ingest(self,name,content,origin,permission,collection=''):
        if not content or len(content)>MAX: raise ValueError('Files must be 1 byte–25 MB.')
        if origin not in KINDS or permission not in RIGHTS: raise ValueError('Invalid origin or permission.')
        mime=media_type(content);sha=hashlib.sha256(content).hexdigest()
        name=Path(str(name)).name[:250];aid=uuid.uuid4().hex
        with self.connect() as c:
            existing=c.execute('SELECT * FROM assets WHERE sha=?',(sha,)).fetchone()
            if existing:return {'duplicate':True,'asset':dict(existing)}
            p=self.folder/sha
            if not p.exists():p.write_bytes(content)
            c.execute('INSERT INTO assets VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(aid,sha,name,mime,len(content),origin,permission,'Uncategorized',suggest(name),str(collection)[:100],'',now(),None))
            row=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
            return {'duplicate':False,'asset':dict(row)}
    def review(self,aid,category,permission,collection,notes):
        if category not in CATEGORIES or permission not in RIGHTS:raise ValueError('Invalid category or permission.')
        with self.connect() as c:
            n=c.execute('UPDATE assets SET category=?,permission=?,collection=?,notes=?,reviewed=? WHERE id=?',(category,permission,str(collection)[:100],str(notes)[:1000],now(),aid)).rowcount
            if not n:raise ValueError('Asset not found.')
    def add_evidence(self,rid,aid,view):
        if view not in {'front','back','side','attachment-full','attachment-detail'}:raise ValueError('Invalid view.')
        with self.connect() as c:
            a=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
            if not a or a['origin']!='original' or not a['mime'].startswith('image/'):raise ValueError('Only original photos may be reference evidence.')
            if not c.execute('SELECT id FROM refs WHERE id=?',(rid,)).fetchone():raise ValueError('Reference not found.')
            profile=c.execute('SELECT collection FROM prl_profiles WHERE ref_id=?',(rid,)).fetchone()
            if profile and profile['collection']!=a['collection']:raise ValueError('Evidence collection differs from profile.')
            for row in c.execute("SELECT decision FROM proposals WHERE status='ACCEPTED'"):
                reg=json.loads(row['decision'])
                if reg.get('reference_id')==rid and reg['source_collection']!=a['collection']:
                    raise ValueError('Evidence collection differs from registered source collection.')
            c.execute('INSERT OR IGNORE INTO evidence VALUES(?,?,?)',(rid,aid,view))
    def proposals(self):
        with self.connect() as c:
            out=[]
            for r in c.execute("SELECT p.*,a.name AS asset_name FROM proposals p JOIN assets a ON a.id=p.asset_id ORDER BY p.created DESC"):
                d=dict(r);d['snapshot']=json.loads(d['snapshot']);d['decision']=json.loads(d['decision']) if d['decision'] else None;out.append(d)
            return out
    def propose(self,aid):
        # Rule-based baseline; no image inference or invented product attributes.
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            a=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
            if not a or a['origin']!='original' or not a['mime'].startswith('image/'):
                raise ValueError('Registration requires an original product photo.')
            if not a['reviewed'] or a['category']!='Product':
                raise ValueError('Review the asset and classify it as Product first.')
            if c.execute("SELECT 1 FROM proposals WHERE asset_id=? AND status IN ('PENDING','ACCEPTED')",(aid,)).fetchone():
                raise ValueError('This asset already has a pending or accepted proposal.')
            revision=c.execute('SELECT COALESCE(MAX(revision),0)+1 FROM proposals WHERE asset_id=?',(aid,)).fetchone()[0]
            pid=uuid.uuid4().hex
            snapshot={'schema_version':1,'method':'filename-only','category_hint':a['proposal'],
                'source_sha256':a['sha'],'collection':a['collection'],'permission':a['permission'],
                'family':None,'variant':None,'observations':[],
                'unknowns':['product identity','shape and count','component sequence','color and finish','dimensions','attachment compatibility'],
                'risk':'individual review','reason':'No vision provider connected'}
            c.execute('INSERT INTO proposals VALUES(?,?,?,?,?,?,?,?,?)',(pid,aid,revision,'local-rules-v1',json.dumps(snapshot),'PENDING',None,now(),None))
            return pid
    def decide_proposal(self,pid,action,family='',variant='',observations='',unknowns='',note='',existing_ref=''):
        if action not in {'accept','reject'}:raise ValueError('Invalid decision.')
        lim=lambda x,n:str(x).strip()[:n]
        family=lim(family,120);variant=lim(variant,160);observations=lim(observations,3000);unknowns=lim(unknowns,2000);note=lim(note,1000)
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=c.execute('SELECT * FROM proposals WHERE id=?',(pid,)).fetchone()
            if not p or p['status']!='PENDING':raise ValueError('Pending proposal not found.')
            a=c.execute('SELECT * FROM assets WHERE id=?',(p['asset_id'],)).fetchone()
            snap=json.loads(p['snapshot'])
            rid=None
            if action=='accept':
                if a['origin']!='original' or a['category']!='Product' or not a['reviewed']:
                    raise ValueError('Source is no longer eligible.')
                if a['permission']!=snap['permission'] or a['collection']!=snap['collection']:
                    raise ValueError('Source rights/collection changed; reject and regenerate proposal.')
                if not observations or not unknowns:
                    raise ValueError('Record visible observations and unresolved fields explicitly.')
                # Never auto-merge even if a filename or visual match exists.
                if existing_ref:
                    # Explicitly block merges until collection-aware verification is implemented.
                    raise ValueError('Existing reference merge is disabled until collection-aware verification is implemented.')
                if not family or not variant:raise ValueError('Family and variant are required.')
                rid='PRL-'+uuid.uuid4().hex[:12].upper()+'-V01'
                c.execute('INSERT INTO refs VALUES(?,?,?,?,?,?)',(rid,family,variant,'LIMITED','unknown',unknowns))
                # Registration creates a claim record, not verified view evidence.
            elif not note:raise ValueError('A rejection reason is required.')
            decision={'action':action,'reference_id':rid,'family':family,'variant':variant,'observations':observations,
                'unresolved_fields':unknowns,'note':note,'source_asset_id':a['id'],
                'source_sha256':a['sha'],'source_collection':a['collection'],'source_permission':a['permission']}
            c.execute('UPDATE proposals SET status=?,decision=?,decided=? WHERE id=?',('ACCEPTED' if action=='accept' else 'REJECTED',json.dumps(decision),now(),pid))
            return decision
    def read_asset(self,aid):
        with self.connect() as c:r=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
        if not r: raise ValueError('Asset not found.')
        return r,(self.folder/r['sha']).read_bytes()
class Handler(BaseHTTPRequestHandler):
    def send(self,code,data,kind='application/json'):
        b=json.dumps(data).encode() if kind=='application/json' else data
        self.send_response(code);self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(b)));self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(b)
    def valid(self):
        host=self.headers.get('Host','')
        return host in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}
    def do_GET(self):
        if not self.valid():return self.send(403,{'error':'Local host only.'})
        p=urlparse(self.path).path
        try:
            if p=='/':return self.send(200,(ROOT/'static/studio.html').read_bytes(),'text/html; charset=utf-8')
            if p=='/inbox':return self.send(200,(ROOT/'static/index.html').read_bytes(),'text/html; charset=utf-8')
            if p in ('/brand-book','/visual-book'):return self.send(200,(ROOT/('static'+p+'.html')).read_bytes(),'text/html; charset=utf-8')
            if p=='/execution':return self.send(200,(ROOT/'static/execution.html').read_bytes(),'text/html; charset=utf-8')
            if p=='/api/execution':return self.send(200,self.server.store.execution_runs())
            if p=='/api/projects':return self.send(200,self.server.store.projects())
            if p=='/api/campaigns':return self.send(200,self.server.store.campaigns())
            if p=='/references':return self.send(200,(ROOT/'static/references.html').read_bytes(),'text/html; charset=utf-8')
            if p=='/api/prl':return self.send(200,self.server.store.prl_state(parse_qs(urlparse(self.path).query).get('id',[''])[0]))
            if p=='/api/qa-jobs':return self.send(200,self.server.store.qa_jobs())
            if p=='/api/assets':return self.send(200,self.server.store.assets())
            if p=='/api/refs':return self.send(200,self.server.store.refs())
            if p=='/api/proposals':return self.send(200,self.server.store.proposals())
            if p.startswith('/media/'):
                r,b=self.server.store.read_asset(p.split('/')[-1]);return self.send(200,b,r['mime'])
            self.send(404,{'error':'Not found'})
        except ValueError as e:self.send(404,{'error':str(e)})
    def do_POST(self):
        if not self.valid() or self.headers.get('Origin') not in {f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'}:return self.send(403,{'error':'Local same-origin requests only.'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if n<=0 or n>MAX*2:raise ValueError('Invalid request size.')
            d=json.loads(self.rfile.read(n));p=urlparse(self.path).path;s=self.server.store
            if p=='/api/execution':return self.send(200,{'id':s.create_execution(d['project_id'],d['version'],d['provider'],d['mode'],d.get('external_permission',False))})
            if p=='/api/execution-output':s.add_execution_output(d['run_id'],d['asset_id'],d['role'],d['variant']);return self.send(200,{'ok':True})
            if p=='/api/execution-metrics':s.record_execution_metrics(d['run_id'],d['seconds'],d.get('cost_idr'),d.get('note',''));return self.send(200,{'ok':True})
            if p=='/api/campaigns':return self.send(200,{'id':s.create_campaign(d['title'],d['start_date'],d['pillar'],d.get('notes',''))})
            if p=='/api/projects':return self.send(200,{'id':s.create_project(d['title'],d['asset_ids'],d['pillar'],d['format'],d['audience'],d['goal'],d.get('facts',''),d.get('campaign_id'),d.get('due',''))})
            if p=='/api/project-revision':return self.send(200,{'version':s.revise_project(d['id'],d['expected_version'],d['concept'],d['caption'])})
            if p=='/api/project-review':return self.send(200,{'status':s.review_project(d['id'],d['version'],d['decision'],d['note'])})
            if p=='/api/prl/profile':s.set_profile(d['ref_id'],d['family_type'],d['name'],d.get('collection',''));return self.send(200,{'ok':True})
            if p=='/api/prl/component':return self.send(200,{'id':s.component(d['ref_id'],d['asset_id'],d['type'],d['name'],d['color'],d.get('material',''),d.get('material_verified',False),d['position'],d['region'],d.get('scope','private'),d.get('note',''),d.get('share',False))})
            if p=='/api/prl/view':s.confirm_view(d['ref_id'],d['asset_id'],d['view'],d['note']);return self.send(200,{'ok':True})
            if p=='/api/prl/lock':return self.send(200,{'version':s.lock_reference(d['ref_id'],d['mode'],d['checks'],d['note'],d.get('host',''))})
            if p=='/api/qa-job':return self.send(200,{'id':s.create_qa_job(d['ref_id'],d['mode'],d.get('host',''))})
            if p=='/api/qa-review':return self.send(200,s.qa_review(d['job_id'],d['asset_id'],d['checks'],d['scores'],d['note'],d['decision']))
            if p=='/api/assets':
                out=s.ingest(d['name'],base64.b64decode(d['data'],validate=True),d['origin'],d['permission'],d.get('collection',''));return self.send(200,out)
            if p=='/api/review':s.review(d['id'],d['category'],d['permission'],d.get('collection',''),d.get('notes',''));return self.send(200,{'ok':True})
            if p=='/api/proposals':return self.send(200,{'id':s.propose(d['asset_id'])})
            if p=='/api/proposal-decision':return self.send(200,s.decide_proposal(d['id'],d['action'],d.get('family',''),d.get('variant',''),d.get('observations',''),d.get('unknowns',''),d.get('note',''),d.get('existing_ref','')))
            if p=='/api/evidence':s.add_evidence(d['ref_id'],d['asset_id'],d['view']);return self.send(200,{'ok':True})
            self.send(404,{'error':'Not found'})
        except (ValueError,KeyError,TypeError,binascii.Error,sqlite3.Error) as e:self.send(400,{'error':str(e)})
def main():
    port=int(os.getenv('WOODYLAND_PORT','8787'));s=ThreadingHTTPServer(('127.0.0.1',port),Handler);s.store=Store(os.getenv('WOODYLAND_DATA',str(ROOT/'data')));print(f'Woodyland Studio: http://127.0.0.1:{port}',flush=True);s.serve_forever()
if __name__=='__main__':main()
