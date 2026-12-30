"""Sprint 05A: explicitly manual provider handoff. No network or model calls."""
import json, uuid
from datetime import datetime, timezone

PROVIDERS = ('GPT', 'Google AI', 'Lumina')
MODES = ('studio', 'contextual', 'editorial', 'enhancement')
ROLES = ('studio-photo', 'editorial-feed', 'editorial-story')
def stamp(): return datetime.now(timezone.utc).isoformat()
def ident(): return 'EX-'+uuid.uuid4().hex[:12].upper()

class ManualExecution:
    def init_execution(self,c):
        c.executescript("""
        CREATE TABLE IF NOT EXISTS execution_runs(id TEXT PRIMARY KEY,project_id TEXT NOT NULL,version INTEGER NOT NULL,provider TEXT NOT NULL,mode TEXT NOT NULL,snapshot TEXT NOT NULL,created TEXT NOT NULL,FOREIGN KEY(project_id,version) REFERENCES studio_drafts(project_id,version));
        CREATE TABLE IF NOT EXISTS execution_outputs(run_id TEXT NOT NULL REFERENCES execution_runs(id),asset_id TEXT NOT NULL REFERENCES assets(id),role TEXT NOT NULL,variant INTEGER NOT NULL,created TEXT NOT NULL,PRIMARY KEY(run_id,role,variant),UNIQUE(run_id,asset_id));
        CREATE TABLE IF NOT EXISTS execution_metrics(run_id TEXT PRIMARY KEY REFERENCES execution_runs(id),seconds INTEGER NOT NULL,cost_idr INTEGER,note TEXT NOT NULL,created TEXT NOT NULL);
        """)
    def create_execution(self,pid,version,provider,mode,external_permission):
        if provider not in PROVIDERS or mode not in MODES: raise ValueError('Select provider and production mode.')
        if external_permission is not True: raise ValueError('Confirm permission for the selected external service before preparing handoff.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=c.execute('SELECT * FROM studio_projects WHERE id=?',(pid,)).fetchone()
            d=c.execute('SELECT * FROM studio_drafts WHERE project_id=? ORDER BY version DESC LIMIT 1',(pid,)).fetchone()
            if not p or not d or d['version']!=version or d['status']!='DIRECTION_APPROVED': raise ValueError('Approve the latest direction first.')
            assets=[dict(a) for a in c.execute('SELECT a.* FROM assets a JOIN studio_project_assets x ON a.id=x.asset_id WHERE x.project_id=? ORDER BY a.id',(pid,))]
            if not assets or any(a['origin']!='original' or not a['mime'].startswith('image/') or a['permission']!='commercial' or not a['reviewed'] for a in assets): raise ValueError('Pilot requires reviewed original product photos with commercial rights.')
            if len({a['collection'] for a in assets})!=1: raise ValueError('Do not mix client collections in a single benchmark.')
            recipe={
              'studio':'Generate an EMPTY seamless ivory studio set with controlled soft lighting. Composite the actual original product cutout, retaining all visible product pixels except tonal/exposure corrections.',
              'contextual':'Generate only an empty premium context. Use the supplied actual product and actual verified host/attachment evidence; do not invent a connection. If unavailable, hold contextual work.',
              'editorial':'Generate an EMPTY botanical editorial environment: soft pink-green floral blur, burgundy/olive/ivory, about 40% quiet space, natural shadows. Composite the original product cutout. Add one purposeful hand-drawn sketch if appropriate.',
              'enhancement':'Use non-generative tonal and exposure corrections only. Preserve product silhouette, pixels, proportions and visible details; do not replace objects.'
            }[mode]
            n=3 if mode in ('editorial','contextual') else 1
            prompt='Woodyland commercial photography pilot — '+mode+'\n'+recipe+'\nNever regenerate product details, beads, sequence, letters, hardware, material or knots. Preserve real attachment and scale. Unknown details must stay unknown. No fabricated logos or text. Do not invent new product angles. If preservation is impossible return HOLD.\nCreate '+str(n)+' proposed direction(s). No product reconstruction.\nCreative direction: '+d['concept']+'\nConfirmed brief facts (do not add claims): '+p['facts']+'\nExports after approval: studio master, editorial feed 1080×1350 and story 1080×1920. Keep an unbranded master; apply supplied authentic logo only in layout. Caption draft: '+d['caption']
            snap={'sources':[{k:a[k] for k in ('id','sha','name','collection','permission')} for a in assets],'prompt':prompt,'recommended_alternatives':n,'caption':d['caption'],'external_permission_attested':True,'method':'manual; no provider call','qa':'HOLD — imported candidates require separate product QA and final review'}
            run=ident();c.execute('INSERT INTO execution_runs VALUES(?,?,?,?,?,?,?)',(run,pid,version,provider,mode,json.dumps(snap),stamp()))
            return run
    def execution_runs(self):
        with self.connect() as c:
            out=[]
            for r in c.execute('SELECT * FROM execution_runs ORDER BY created DESC'):
                d=dict(r);d['snapshot']=json.loads(d['snapshot']);d['outputs']=[dict(a) for a in c.execute('SELECT x.*,a.name,a.permission FROM execution_outputs x JOIN assets a ON a.id=x.asset_id WHERE x.run_id=? ORDER BY role,variant',(r['id'],))]
                m=c.execute('SELECT * FROM execution_metrics WHERE run_id=?',(r['id'],)).fetchone();d['metrics']=dict(m) if m else None
                sources=d['snapshot']['sources']
                d['source_current']=all(c.execute("SELECT 1 FROM assets WHERE id=? AND sha=? AND collection=? AND permission='commercial' AND reviewed IS NOT NULL",(a['id'],a['sha'],a['collection'])).fetchone() is not None for a in sources)
                d['release']='HOLD — requires independent QA and final package approval'
                out.append(d)
            return out
    def add_execution_output(self,run,aid,role,variant):
        if role not in ROLES or type(variant) is not int or not 1<=variant<=3: raise ValueError('Select output role and variant 1–3.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT * FROM execution_runs WHERE id=?',(run,)).fetchone()
            a=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
            if not r or not a or a['origin']!='generated' or not a['mime'].startswith('image/'): raise ValueError('Import the actual edited/generated image as a derivative first.')
            snap=json.loads(r['snapshot'])
            if a['collection']!=snap['sources'][0]['collection']:raise ValueError('Output must be in the source collection.')
            if variant>snap['recommended_alternatives']:raise ValueError('Variant exceeds the initial production allocation.')
            c.execute('INSERT INTO execution_outputs VALUES(?,?,?,?,?)',(run,aid,role,variant,stamp()))
    def record_execution_metrics(self,run,seconds,cost_idr,note):
        if type(seconds) is not int or seconds<0 or seconds>864000 or (cost_idr is not None and (type(cost_idr) is not int or cost_idr<0)):raise ValueError('Record elapsed seconds and actual incremental IDR cost, or leave unknown.')
        with self.connect() as c:
            if not c.execute('SELECT 1 FROM execution_runs WHERE id=?',(run,)).fetchone():raise ValueError('Run not found.')
            c.execute('INSERT INTO execution_metrics VALUES(?,?,?,?,?) ON CONFLICT(run_id) DO UPDATE SET seconds=excluded.seconds,cost_idr=excluded.cost_idr,note=excluded.note,created=excluded.created',(run,seconds,cost_idr,str(note or '')[:2000],stamp()))
