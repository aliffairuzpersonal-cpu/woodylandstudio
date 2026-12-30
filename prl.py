"""Sprint 03: manual evidence review and deterministic commercial eligibility.

No image inference or publishing. All visual judgments are founder attestations.
"""
import json, uuid, math
from datetime import datetime, timezone

FAMILIES = ('Bag charm', 'Phone charm', 'Beaded cutlery')
TYPES = ('Bead', 'Cord', 'Clasp', 'Connector', 'Tag', 'Letter', 'Cutlery base', 'Other')
ATTRS = ('identity', 'shape_count', 'sequence', 'color_finish', 'lettering', 'scale', 'structure', 'attachment')
GUIDES = {
    'front': 'Capture the entire product face in daylight, in focus, on a neutral background.',
    'back': 'Flip the exact product; capture all reverse surfaces and hidden joins.',
    'side': 'Capture the exact product at an oblique angle with a ruler or known scale.',
    'attachment-full': 'Show the entire real product physically attached to the intended host.',
    'attachment-detail': 'Close-up of the actual closed clasp and host anchor, both connections visible.',
}
def stamp(): return datetime.now(timezone.utc).isoformat()
def clean(s,n=500): return str(s or '').strip()[:n]
def ident(prefix): return prefix+uuid.uuid4().hex[:12].upper()

class ReferenceQA:
    def init_prl(self,c):
        c.executescript("""
        CREATE TABLE IF NOT EXISTS prl_profiles(ref_id TEXT PRIMARY KEY REFERENCES refs(id), family_type TEXT NOT NULL, name TEXT NOT NULL, collection TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS prl_components(id TEXT PRIMARY KEY, ref_id TEXT NOT NULL REFERENCES refs(id), asset_id TEXT NOT NULL REFERENCES assets(id), type TEXT NOT NULL, name TEXT NOT NULL, color TEXT NOT NULL, material TEXT NOT NULL, material_verified INTEGER NOT NULL, position INTEGER NOT NULL, region TEXT NOT NULL, scope TEXT NOT NULL, note TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS prl_component_library(id TEXT PRIMARY KEY, type TEXT NOT NULL, name TEXT NOT NULL, color TEXT NOT NULL, material TEXT NOT NULL, material_verified INTEGER NOT NULL, component_id TEXT NOT NULL REFERENCES prl_components(id), UNIQUE(component_id));
        CREATE TABLE IF NOT EXISTS prl_view_reviews(ref_id TEXT NOT NULL, asset_id TEXT NOT NULL, view TEXT NOT NULL, note TEXT NOT NULL, reviewed TEXT NOT NULL, PRIMARY KEY(ref_id,asset_id,view), FOREIGN KEY(ref_id,asset_id,view) REFERENCES evidence(ref_id,asset_id,view));
        CREATE TABLE IF NOT EXISTS prl_locks(ref_id TEXT NOT NULL REFERENCES refs(id), version INTEGER NOT NULL, snapshot TEXT NOT NULL, created TEXT NOT NULL, PRIMARY KEY(ref_id,version));
        CREATE TABLE IF NOT EXISTS prl_jobs(id TEXT PRIMARY KEY, ref_id TEXT NOT NULL REFERENCES refs(id), mode TEXT NOT NULL, host TEXT NOT NULL, created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS prl_reviews(id TEXT PRIMARY KEY, job_id TEXT NOT NULL REFERENCES prl_jobs(id), asset_id TEXT NOT NULL REFERENCES assets(id), attempt INTEGER NOT NULL, verdict TEXT NOT NULL, details TEXT NOT NULL, created TEXT NOT NULL, UNIQUE(job_id,attempt), UNIQUE(job_id,asset_id));
        """)
    def _profile(self,c,rid):
        p=c.execute('SELECT * FROM prl_profiles WHERE ref_id=?',(rid,)).fetchone()
        if not p: raise ValueError('Set the product family and collection first.')
        return p
    def _source(self,c,aid,collection,commercial=False):
        a=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
        if not a or a['origin']!='original' or not a['mime'].startswith('image/') or a['category']!='Product' or not a['reviewed'] or a['collection']!=collection or a['permission']=='unknown':
            raise ValueError('Use a reviewed original product photo in the same collection with known rights.')
        if commercial and a['permission']!='commercial':
            raise ValueError('Commercial reuse permission is required.')
        return a
    def set_profile(self,rid,family_type,name,collection):
        if family_type not in FAMILIES or not clean(name): raise ValueError('Choose a supported family and name.')
        collection=clean(collection,100)
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM refs WHERE id=?',(rid,)).fetchone(): raise ValueError('Reference not found.')
            old=c.execute('SELECT * FROM prl_profiles WHERE ref_id=?',(rid,)).fetchone()
            if old and old['collection']!=collection: raise ValueError('Collection cannot be changed; create a new reference.')
            for row in c.execute("SELECT decision FROM proposals WHERE status='ACCEPTED'"):
                d=json.loads(row['decision'])
                if d.get('reference_id')==rid and d['source_collection']!=collection: raise ValueError('Collection must match original registration.')
            c.execute('INSERT INTO prl_profiles VALUES(?,?,?,?) ON CONFLICT(ref_id) DO UPDATE SET family_type=excluded.family_type,name=excluded.name',(rid,family_type,clean(name),collection))
    def component(self,rid,aid,type,name,color,material,material_verified,position,region,scope='private',note='',share=False):
        if type not in TYPES or not clean(name) or not clean(color): raise ValueError('Type, name and observed color required.')
        if scope not in ('private','generic'): raise ValueError('Invalid scope.')
        if not isinstance(position,int) or isinstance(position,bool) or position<1 or position>1000: raise ValueError('Position must be 1–1000.')
        if not isinstance(region,list) or len(region)!=4 or not all(isinstance(v,(float,int)) and not isinstance(v,bool) and math.isfinite(v) for v in region):
            raise ValueError('Select a photo region.')
        x,y,w,h=region
        if min(x,y)<0 or min(w,h)<=0 or x+w>1.000001 or y+h>1.000001: raise ValueError('Region outside photo.')
        verified=material_verified is True
        if verified and not clean(material): raise ValueError('Confirmed material required.')
        if not verified: material='Unknown'
        if share and scope!='generic': raise ValueError('Client-specific components cannot be shared.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            p=self._profile(c,rid); self._source(c,aid,p['collection'])
            if not c.execute('SELECT 1 FROM evidence WHERE ref_id=? AND asset_id=?',(rid,aid)).fetchone(): raise ValueError('Link this photograph as evidence before annotating it.')
            if c.execute('SELECT 1 FROM prl_components WHERE ref_id=? AND position=?',(rid,position)).fetchone(): raise ValueError('Sequence position already exists.')
            cid=ident('CMP-')
            c.execute('INSERT INTO prl_components VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',(cid,rid,aid,type,clean(name),clean(color),clean(material),int(verified),position,json.dumps(region),scope,clean(note)))
            if share:
                # The shared record contains no client, photo, region, or private design name.
                c.execute('INSERT INTO prl_component_library VALUES(?,?,?,?,?,?,?)',(ident('GEN-'),type,clean(type+' / '+color),clean(color),clean(material),int(verified),cid))
            return cid
    def confirm_view(self,rid,aid,view,note):
        if view not in GUIDES or not clean(note): raise ValueError('Record what was verified in the real photo.')
        with self.connect() as c:
            p=self._profile(c,rid);self._source(c,aid,p['collection'])
            if not c.execute('SELECT 1 FROM evidence WHERE ref_id=? AND asset_id=? AND view=?',(rid,aid,view)).fetchone(): raise ValueError('Link evidence first.')
            c.execute('INSERT INTO prl_view_reviews VALUES(?,?,?,?,?) ON CONFLICT(ref_id,asset_id,view) DO UPDATE SET note=excluded.note,reviewed=excluded.reviewed',(rid,aid,view,clean(note),stamp()))
    def _snapshot(self,c,rid):
        p=self._profile(c,rid)
        comps=[dict(r) for r in c.execute('SELECT * FROM prl_components WHERE ref_id=? ORDER BY position',(rid,))]
        views=[dict(r) for r in c.execute('SELECT * FROM prl_view_reviews WHERE ref_id=? ORDER BY view,asset_id',(rid,))]
        for item in comps+views:
            a=self._source(c,item['asset_id'],p['collection'],True)
            item['source_sha']=a['sha']
        return {'profile':dict(p),'components':comps,'views':views}
    def requirements(self,c,rid,mode='studio'):
        required=['front','back','side']
        if mode=='contextual': required+=['attachment-full','attachment-detail']
        issues=[]
        try: snap=self._snapshot(c,rid)
        except ValueError as e:return [str(e)],None
        if not snap['components']: issues.append('Annotate and order all visible components.')
        # Distinct photos are needed for physically distinct views.
        def match(i,used):
            if i==len(required): return True
            return any(match(i+1,used|{v['asset_id']}) for v in snap['views'] if v['view']==required[i] and v['asset_id'] not in used)
        for v in required:
            if not any(j['view']==v for j in snap['views']): issues.append(GUIDES[v])
        if not issues and not match(0,set()): issues.append('Supply distinct original photos for each required view.')
        return issues,snap
    def lock_reference(self,rid,mode,checks,note,host=''):
        if mode not in ('studio','contextual') or not clean(note): raise ValueError('Choose a use case and record founder confirmation.')
        if mode=='contextual' and not clean(host): raise ValueError('Name the exact verified host/anchor.')
        required=set(ATTRS)-({'attachment'} if mode=='studio' else set())
        if not isinstance(checks,dict) or any(checks.get(k)!='pass' for k in required): raise ValueError('Every required integrity check must explicitly pass.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            issues,snap=self.requirements(c,rid,mode)
            if issues: raise ValueError('HOLD: '+'; '.join(issues))
            v=c.execute('SELECT COALESCE(MAX(version),0)+1 FROM prl_locks WHERE ref_id=?',(rid,)).fetchone()[0]
            record={'evidence':snap,'mode':mode,'host':clean(host),'checks':checks,'note':clean(note),'method':'human-attested'}
            c.execute('INSERT INTO prl_locks VALUES(?,?,?,?)',(rid,v,json.dumps(record,sort_keys=True),stamp()))
            # Old Sprint 02 status stays LIMITED; readiness is computed dynamically.
            return v
    def _ready(self,c,rid,mode,host=''):
        issues,snap=self.requirements(c,rid,mode)
        if issues:return issues,None
        locks=c.execute('SELECT * FROM prl_locks WHERE ref_id=? ORDER BY version DESC',(rid,)).fetchall()
        for r in locks:
            d=json.loads(r['snapshot'])
            if d['evidence']==snap and (mode=='studio' or (d['mode']=='contextual' and d['host']==clean(host))):
                return [],r['version']
        return ['Founder lock required for this current evidence and exact intended use.'],None
    def prl_state(self,rid):
        with self.connect() as c:
            p=c.execute('SELECT * FROM prl_profiles WHERE ref_id=?',(rid,)).fetchone()
            if not c.execute('SELECT 1 FROM refs WHERE id=?',(rid,)).fetchone():raise ValueError('Reference not found.')
            comps=[dict(r) for r in c.execute('SELECT * FROM prl_components WHERE ref_id=? ORDER BY position',(rid,))]
            for d in comps:d['region']=json.loads(d['region'])
            views=[dict(r) for r in c.execute('SELECT * FROM prl_view_reviews WHERE ref_id=?',(rid,))]
            issues,version=self._ready(c,rid,'studio')
            # Only expose generic metadata; never client asset IDs or crops.
            library=[{k:r[k] for k in ('id','type','name','color','material','material_verified')} for r in c.execute('SELECT * FROM prl_component_library ORDER BY type,name')]
            return {'profile':dict(p) if p else None,'components':comps,'views':views,'studio_issues':issues,'studio_version':version,'library':library,'guides':GUIDES}
    def create_qa_job(self,rid,mode,host=''):
        if mode not in ('studio','contextual') or (mode=='contextual' and not clean(host)):raise ValueError('Choose mode and exact host.')
        with self.connect() as c:
            if not c.execute('SELECT 1 FROM refs WHERE id=?',(rid,)).fetchone():raise ValueError('Reference not found.')
            jid=ident('QA-');c.execute('INSERT INTO prl_jobs VALUES(?,?,?,?,?)',(jid,rid,mode,clean(host),stamp()));return jid
    def qa_review(self,jid,aid,checks,scores,note,decision):
        if decision not in ('approve','revise','reject') or not clean(note):raise ValueError('Record a decision and its reason.')
        if not isinstance(checks,dict) or not isinstance(scores,dict):raise ValueError('Supply checks and scores.')
        if any(v not in ('pass','fail','unknown') for v in checks.values()):raise ValueError('Invalid check result.')
        if set(scores)!={'photography','brand','creativity'} or any(not isinstance(v,int) or isinstance(v,bool) or not 1<=v<=5 for v in scores.values()):raise ValueError('Score each creative dimension 1–5.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            j=c.execute('SELECT * FROM prl_jobs WHERE id=?',(jid,)).fetchone()
            a=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
            if not j or not a or not a['mime'].startswith('image/') or a['origin']!='generated' or not a['reviewed']:raise ValueError('Use a reviewed generated image candidate.')
            p=self._profile(c,j['ref_id'])
            if a['collection']!=p['collection']:raise ValueError('Candidate collection differs from reference.')
            previous=c.execute('SELECT * FROM prl_reviews WHERE job_id=? ORDER BY attempt DESC',(jid,)).fetchone()
            attempt=previous['attempt']+1 if previous else 1
            if previous and previous['verdict'] in ('APPROVED','REJECTED','HUMAN_REVIEW'):raise ValueError('Job is closed to further automated retries.')
            if attempt>3:raise ValueError('Two targeted retries exhausted; human review required.')
            if c.execute('SELECT 1 FROM prl_reviews WHERE job_id=? AND asset_id=?',(jid,aid)).fetchone():raise ValueError('Use a distinct revised candidate.')
            issues,version=self._ready(c,j['ref_id'],j['mode'],j['host'])
            required=set(ATTRS)-({'attachment'} if j['mode']=='studio' else set())
            issues += [k+': '+checks.get(k,'unknown') for k in sorted(required) if checks.get(k)!='pass']
            if a['permission']!='commercial':issues.append('Candidate commercial rights not confirmed.')
            if decision=='approve' and issues:raise ValueError('HOLD: '+'; '.join(issues))
            verdict='APPROVED' if decision=='approve' else 'REJECTED' if decision=='reject' else 'HUMAN_REVIEW' if attempt==3 else 'REVISE'
            details={'checks':checks,'scores':scores,'decision':decision,'note':clean(note,1500),'issues':issues,'reference_version':version,'method':'human-attested','candidate_sha':a['sha']}
            c.execute('INSERT INTO prl_reviews VALUES(?,?,?,?,?,?,?)',(ident('REV-'),jid,aid,attempt,verdict,json.dumps(details),stamp()))
            return {'attempt':attempt,'verdict':verdict,'details':details}
    def qa_jobs(self):
        with self.connect() as c:
            out=[]
            for r in c.execute('SELECT * FROM prl_jobs ORDER BY created DESC'):
                d=dict(r);d['reviews']=[]
                for x in c.execute('SELECT * FROM prl_reviews WHERE job_id=? ORDER BY attempt',(r['id'],)):
                    y=dict(x);y['details']=json.loads(y['details']);d['reviews'].append(y)
                d['current_eligibility']='HOLD'
                if d['reviews'] and d['reviews'][-1]['verdict']=='APPROVED':
                    last=d['reviews'][-1]
                    issues,version=self._ready(c,r['ref_id'],r['mode'],r['host'])
                    candidate=c.execute('SELECT * FROM assets WHERE id=?',(last['asset_id'],)).fetchone()
                    profile=self._profile(c,r['ref_id'])
                    if not issues and version==last['details']['reference_version'] and candidate and candidate['permission']=='commercial' and candidate['collection']==profile['collection'] and candidate['sha']==last['details']['candidate_sha'] and candidate['reviewed']:
                        d['current_eligibility']='HUMAN_APPROVED'
                out.append(d)
            return out
