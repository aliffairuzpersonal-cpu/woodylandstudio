"""Sprint 04: directed, local-only creative workspace. No model calls."""
import json, uuid
from datetime import date, datetime, timezone
PILLARS={'World','Making','Experience','Made Together'}
FORMATS={'Studio photography','Editorial photography','Feed post','Story','Carousel','Reel brief','Campaign creative'}
AUDIENCES={'B2B partner','Retail customer','Event participant','Mixed'}
def now(): return datetime.now(timezone.utc).isoformat()
def clipped(value,n=200):return str(value or '').strip()[:n]
def id_for(prefix):return prefix+uuid.uuid4().hex[:12].upper()
class StudioWorkspace:
    def init_workspace(self,c):
        c.executescript("""
        CREATE TABLE IF NOT EXISTS studio_campaigns(id TEXT PRIMARY KEY,title TEXT NOT NULL,start_date TEXT NOT NULL,pillar TEXT NOT NULL,notes TEXT NOT NULL,created TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS studio_projects(id TEXT PRIMARY KEY,title TEXT NOT NULL,campaign_id TEXT REFERENCES studio_campaigns(id),pillar TEXT NOT NULL,format TEXT NOT NULL,audience TEXT NOT NULL,goal TEXT NOT NULL,facts TEXT NOT NULL,created TEXT NOT NULL,due TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS studio_project_assets(project_id TEXT REFERENCES studio_projects(id),asset_id TEXT REFERENCES assets(id),PRIMARY KEY(project_id,asset_id));
        CREATE TABLE IF NOT EXISTS studio_drafts(project_id TEXT REFERENCES studio_projects(id),version INTEGER NOT NULL,concept TEXT NOT NULL,caption TEXT NOT NULL,status TEXT NOT NULL,created TEXT NOT NULL,PRIMARY KEY(project_id,version));
        CREATE TABLE IF NOT EXISTS studio_feedback(id TEXT PRIMARY KEY,project_id TEXT NOT NULL,version INTEGER NOT NULL,decision TEXT NOT NULL,note TEXT NOT NULL,created TEXT NOT NULL,FOREIGN KEY(project_id,version) REFERENCES studio_drafts(project_id,version));
        """)
    def create_campaign(self,title,start_date,pillar,notes=''):
        title=clipped(title)
        if not title or pillar not in PILLARS:raise ValueError('Enter a campaign name and valid pillar.')
        try:date.fromisoformat(start_date)
        except (ValueError,TypeError):raise ValueError('Choose a valid campaign date.')
        cid=id_for('CAM-')
        with self.connect() as c:c.execute('INSERT INTO studio_campaigns VALUES(?,?,?,?,?,?)',(cid,title,start_date,pillar,clipped(notes,2000),now()))
        return cid
    def campaigns(self):
        with self.connect() as c:return [dict(r) for r in c.execute('SELECT * FROM studio_campaigns ORDER BY start_date,created')]
    def create_project(self,title,asset_ids,pillar,format,audience,goal,facts='',campaign_id=None,due=''):
        title=clipped(title);goal=clipped(goal,1200);facts=clipped(facts,2500)
        if not title or not goal or pillar not in PILLARS or format not in FORMATS or audience not in AUDIENCES:raise ValueError('Complete the guided brief.')
        if not isinstance(asset_ids,list) or not 1<=len(asset_ids)<=20 or any(not isinstance(a,str) for a in asset_ids):raise ValueError('Select 1–20 source assets.')
        if due:
            try:date.fromisoformat(due)
            except (ValueError,TypeError):raise ValueError('Choose a valid due date.')
        pid=id_for('CRE-')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if campaign_id and not c.execute('SELECT 1 FROM studio_campaigns WHERE id=?',(campaign_id,)).fetchone():raise ValueError('Campaign not found.')
            for aid in set(asset_ids):
                a=c.execute('SELECT * FROM assets WHERE id=?',(aid,)).fetchone()
                if not a:raise ValueError('Source asset not found.')
            c.execute('INSERT INTO studio_projects VALUES(?,?,?,?,?,?,?,?,?,?)',(pid,title,campaign_id or None,pillar,format,audience,goal,facts,now(),due))
            c.executemany('INSERT INTO studio_project_assets VALUES(?,?)',[(pid,a) for a in dict.fromkeys(asset_ids)])
            prompts={
                'World':('A quiet detail, a little wonder.','Editorial atmosphere; one tactile subject, restrained composition.'),
                'Making':('Pick, play, make it yours.','Show one real material or process; no invented making steps.'),
                'Experience':('Make a moment your own.','Use real documentation and preserve people/context; no fabricated event.'),
                'Made Together':('Good things come together.','Show the actual shared creation; no unconfirmed partner claim.')
            }
            caption,direction=prompts[pillar]
            concept=f'Proposed direction: {direction}\nFormat: {format}. Audience: {audience}. Goal: {goal}.\nKeep product identity and all attachment details accurate. Review source rights and reference lock before commercial use. Use only confirmed facts supplied in the brief.'
            if facts:concept+='\nFounder-supplied facts (verify before publishing): '+facts
            c.execute('INSERT INTO studio_drafts VALUES(?,?,?,?,?,?)',(pid,1,concept,caption,'DRAFT',now()))
        return pid
    def projects(self):
        with self.connect() as c:
            out=[]
            for row in c.execute('SELECT * FROM studio_projects ORDER BY created DESC'):
                p=dict(row);p['assets']=[dict(a) for a in c.execute('SELECT a.id,a.name,a.origin,a.permission,a.mime,a.collection FROM assets a JOIN studio_project_assets x ON a.id=x.asset_id WHERE x.project_id=? ORDER BY x.rowid',(p['id'],))]
                p['drafts']=[dict(x) for x in c.execute('SELECT * FROM studio_drafts WHERE project_id=? ORDER BY version',(p['id'],))]
                p['feedback']=[dict(x) for x in c.execute('SELECT * FROM studio_feedback WHERE project_id=? ORDER BY created',(p['id'],))]
                p['rights_hold']=any(a['permission']!='commercial' for a in p['assets'])
                p['commercial_output_status']='HOLD — no rendered candidate / independent QA in this workspace'
                out.append(p)
            return out
    def revise_project(self,pid,expected_version,concept,caption):
        concept=clipped(concept,6000);caption=clipped(caption,3000)
        if not concept or not caption:raise ValueError('Concept and caption cannot be empty.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            old=c.execute('SELECT * FROM studio_drafts WHERE project_id=? ORDER BY version DESC LIMIT 1',(pid,)).fetchone()
            if not old or old['version']!=expected_version:raise ValueError('Draft changed; reload before saving.')
            v=old['version']+1;c.execute('INSERT INTO studio_drafts VALUES(?,?,?,?,?,?)',(pid,v,concept,caption,'DRAFT',now()));return v
    def review_project(self,pid,version,decision,note):
        if decision not in ('approve-direction','revise','reject') or not clipped(note):raise ValueError('Record a decision and reason.')
        with self.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            d=c.execute('SELECT * FROM studio_drafts WHERE project_id=? ORDER BY version DESC LIMIT 1',(pid,)).fetchone()
            if not d or d['version']!=version or d['status']!='DRAFT':raise ValueError('Review the latest unreviewed draft.')
            status={'approve-direction':'DIRECTION_APPROVED','revise':'REVISION_REQUESTED','reject':'REJECTED'}[decision]
            c.execute('UPDATE studio_drafts SET status=? WHERE project_id=? AND version=?',(status,pid,version))
            c.execute('INSERT INTO studio_feedback VALUES(?,?,?,?,?,?)',(id_for('FB-'),pid,version,decision,clipped(note,1500),now()))
            return status
