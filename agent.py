"""Local, human-reviewed job application assistant. Python 3.11+."""
import argparse, csv, datetime as dt, json, os, re, sqlite3, sys
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent
DB=ROOT/'data'/'applications.sqlite3'
STATES=('DISCOVERED','REVIEW','APPROVED','SUBMITTED','REJECTED','BLOCKED','CLOSED')


def conn():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB)
    c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    c.executescript('''CREATE TABLE IF NOT EXISTS companies(id INTEGER PRIMARY KEY,market TEXT,company TEXT,priority TEXT,role_family TEXT,careers_url TEXT,verification TEXT);
    CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY AUTOINCREMENT,company TEXT NOT NULL,market TEXT,title TEXT NOT NULL,url TEXT NOT NULL UNIQUE,requisition TEXT,description TEXT DEFAULT '',status TEXT DEFAULT 'DISCOVERED',fit INTEGER DEFAULT 0,eligibility TEXT DEFAULT 'Unverified',resume TEXT DEFAULT '',approval_at TEXT,submitted_at TEXT,confirmation TEXT,notes TEXT DEFAULT '',created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,job_id INTEGER NOT NULL,at TEXT DEFAULT CURRENT_TIMESTAMP,event TEXT NOT NULL,detail TEXT,FOREIGN KEY(job_id) REFERENCES jobs(id));''')
    return c


def init():
    with conn() as c:
        if c.execute('SELECT COUNT(*) FROM companies').fetchone()[0]==0:
            with open(ROOT/'data'/'companies.csv',newline='',encoding='utf8') as f:
                for r in csv.DictReader(f):
                    c.execute('INSERT INTO companies VALUES (?,?,?,?,?,?,?)',(r['id'],r['market'],r['company'],r['priority'],r['role_family'],r['careers_url'],r['verification']))
        with open(ROOT/'data'/'seed_jobs.csv',newline='',encoding='utf8') as f:
            for r in csv.DictReader(f):
                c.execute('INSERT OR IGNORE INTO jobs(company,market,title,url,requisition,eligibility) VALUES (?,?,?,?,?,?)',(r['company'],r['market'],r['title'],r['url'],r['requisition'],'Opening and sponsorship not reverified'))
    print('Database ready:',DB)


def add(company,market,title,url,description='',eligibility='Unverified'):
    if urlparse(url).scheme not in ('http','https') or not urlparse(url).hostname: raise ValueError('Valid job URL required')
    with conn() as c:
        c.execute('INSERT OR IGNORE INTO jobs(company,market,title,url,description,eligibility) VALUES (?,?,?,?,?,?)',(company,market,title,url,description,eligibility))
        row=c.execute('SELECT id FROM jobs WHERE url=?',(url,)).fetchone()
        print('Job ID:',row['id'])


def score(job):
    text=(job['title']+' '+(job['description'] or '')).lower()
    terms={'machine learning':15,'research engineer':14,'software engineer':13,'backend':14,'java':10,'spring':10,'kafka':12,'kubernetes':10,'python':10,'deep learning':12,'scientific':12,'data scientist':10,'intern':6,'computer vision':10,'pytorch':10}
    val=min(100,12+sum(w for t,w in terms.items() if t in text))
    if re.search(r'japanese (required|fluency|native)|jlpt n[123] required',text):val=max(0,val-35)
    if re.search(r'citizenship required|citizens only|permanent residents only',text):val=max(0,val-45)
    return val


def rank():
    with conn() as c:
        jobs=c.execute('SELECT * FROM jobs').fetchall()
        for j in jobs:c.execute('UPDATE jobs SET fit=? WHERE id=?',(score(j),j['id']))
        for j in c.execute('SELECT id,company,title,fit,status,eligibility FROM jobs ORDER BY fit DESC,id LIMIT 30'):
            print(f"#{j['id']:03d} {j['fit']:3d}/100 {j['company']} | {j['title']} | {j['status']} | {j['eligibility']}")
    print('Scores are keyword heuristics, not hiring probabilities or eligibility decisions.')


def show(job_id):
    with conn() as c:
        j=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not j:raise ValueError('Unknown job')
        for k in j.keys():print(f'{k}: {j[k]}')


def transition(job_id,new,detail=''):
    if new not in STATES:raise ValueError('Invalid state')
    with conn() as c:
        j=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not j:raise ValueError('Unknown job')
        allowed={'DISCOVERED':{'REVIEW','BLOCKED','CLOSED'},'REVIEW':{'APPROVED','REJECTED','BLOCKED'},'APPROVED':{'REVIEW','SUBMITTED','BLOCKED'},'SUBMITTED':set(),'REJECTED':{'REVIEW'},'BLOCKED':{'REVIEW'},'CLOSED':{'REVIEW'}}
        if new not in allowed[j['status']]:raise ValueError(f"Not allowed: {j['status']} -> {new}")
        if new=='APPROVED':
            token=input(f'Type APPROVE {job_id} to authorise review completion (NOT submission): ')
            if token!=f'APPROVE {job_id}':raise ValueError('Approval not given')
        if new=='SUBMITTED':
            if not detail.strip():raise ValueError('Confirmation ID or evidence required. Never infer submission.')
            token=input(f'Type CONFIRM {job_id} after YOU submitted in the browser: ')
            if token!=f'CONFIRM {job_id}':raise ValueError('Submission not confirmed')
        fields={'APPROVED':('approval_at',dt.datetime.now(dt.timezone.utc).isoformat()),'SUBMITTED':('submitted_at',dt.datetime.now(dt.timezone.utc).isoformat())}
        c.execute('UPDATE jobs SET status=? WHERE id=?',(new,job_id))
        if new in fields:
            field,value=fields[new];c.execute(f'UPDATE jobs SET {field}=? WHERE id=?',(value,job_id))
        if new=='SUBMITTED':c.execute('UPDATE jobs SET confirmation=? WHERE id=?',(detail,job_id))
        c.execute('INSERT INTO events(job_id,event,detail) VALUES (?,?,?)',(job_id,new,detail))
    print('Updated',job_id,new)


def tailor(job_id):
    """Evidence-only resume DOCX; editable, requires review before use."""
    from docx import Document
    from docx.shared import Inches,Pt
    p=json.loads((ROOT/'data'/'profile.json').read_text())
    with conn() as c:
        j=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not j:raise ValueError('Unknown job')
        title=j['title'].lower()
        d=Document();sec=d.sections[0];sec.top_margin=Inches(.6);sec.bottom_margin=Inches(.6)
        style=d.styles['Normal'];style.font.name='Calibri';style.font.size=Pt(9)
        d.add_heading('Simron Bhuyan',0)
        d.add_paragraph('simronbhuyan@u.nus.edu | +65 81616635 | linkedin.com/in/simronbhuyan')
        d.add_heading('SUMMARY',level=2)
        focus='scientific machine learning and published deep learning research' if any(t in title for t in ('research','ai','ml','scientific','sensing','fusion')) else 'backend platforms, distributed systems and production engineering'
        d.add_paragraph(f'NUS MSc AI for Science student with approximately two years of Dell Technologies software engineering experience, focusing on {focus}. Seeking a role aligned with the verified experience below.')
        d.add_heading('EDUCATION',level=2)
        d.add_paragraph('National University of Singapore | MSc Artificial Intelligence for Science | Aug 2026 – Dec 2027 (expected)')
        d.add_paragraph('IIIT Bhubaneswar | BTech Computer Engineering | Dec 2020 – Jun 2024 | Top 10 in cohort')
        d.add_heading('PROFESSIONAL EXPERIENCE',level=2)
        d.add_paragraph('Dell Technologies | Software Engineer 2 | Apr 2025 – Jul 2026')
        bullets=[
          'Developed an ML-powered production log analysis system to identify anomalous patterns and support root-cause detection; resume reports 80% reduction in incident diagnosis time (metric requires confirmation).',
          'Developed a React and Spring Boot Resync Dashboard to provide operational visibility and automate synchronisation between vendor APIs and internal databases.',
          'Led migration of an Events Platform from Pivotal Cloud Foundry to Kubernetes, including integrations, deployment automation and performance testing.',
          'Built automated Snyk remediation across more than 20 microservices; resume reports over 80% reduction in manual security remediation effort.',
          'Migrated APIs to a DevOps gateway template and secrets to HashiCorp Vault; served as team Security Champion.' ]
        if 'backend' in title or 'software' in title or 'data' in title:bullets=[bullets[2],bullets[1],bullets[3],bullets[0],bullets[4]]
        for b in bullets:d.add_paragraph(b,style='List Bullet')
        d.add_paragraph('Dell Technologies | Software Engineer 1 | Aug 2024 – Mar 2025')
        for b in ['Built event-driven Spring Boot microservices using Kafka for vendor-to-database synchronisation.','Developed Python REST APIs and a React dashboard for email deliverability analytics.','Improved API/database processing and configured Splunk monitoring and production alerting.']:d.add_paragraph(b,style='List Bullet')
        d.add_heading('RESEARCH AND SELECTED PROJECTS',level=2)
        research=[
          'IEEE CCIS 2024: Weed Identification using Deep Learning and Meta-Heuristic Algorithms; hybrid CNN optimisation using GA, PSO and Grey Wolf Optimizer; reported 96.57% accuracy.',
          'NUS coursework: explored scientific datasets including Raman spectra, butterfly-wing data and materials, considering scientific background and acquisition context (methods/results not independently verified).',
          'AI for Optics coursework: exposure to inverse design of photonic structures relevant to quantum computing (coursework, not independent chip fabrication).',
          'ProBuddy: built multi-agent applicant assistance with FastAPI, LangChain, ChromaDB and Angular; RAG-based retrieval and stateful orchestration.',
          'SciLab: developed a TypeScript physics and chemistry simulation platform.' ]
        if 'backend' in title or 'platform' in title:research=[research[3],research[0],research[4],research[1],research[2]]
        for b in research:d.add_paragraph(b,style='List Bullet')
        d.add_heading('SKILLS',level=2)
        d.add_paragraph('Python, Java, SQL, Spring Boot, FastAPI, Kafka, Redis, React, Kubernetes, Docker, PyTorch, scikit-learn, TensorFlow, LangChain, GitLab CI/CD, Splunk')
        out=ROOT/'outputs'/f'job_{job_id:03d}_tailored_REVIEW.docx';out.parent.mkdir(exist_ok=True)
        d.save(out)
        c.execute('UPDATE jobs SET resume=? WHERE id=?',(str(out.relative_to(ROOT)),job_id))
    print('Created:',out,'\nDRAFT: verify all claims and formatting before use.')


def export():
    with conn() as c:
        rows=c.execute('SELECT * FROM jobs ORDER BY id').fetchall()
        out=ROOT/'outputs'/'application_tracker.csv'
        with open(out,'w',newline='',encoding='utf8') as f:
            w=csv.writer(f);w.writerow(rows[0].keys() if rows else ['id']);w.writerows([tuple(r) for r in rows])
        print('Exported',out)


def browser(job_id):
    """Browser assist: fills a limited set of known fields; never clicks submit."""
    from playwright.sync_api import sync_playwright
    with conn() as c:
        j=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not j:raise ValueError('Unknown job')
        url=j['url']
    print('Opening',url,'\nOnly fields explicitly listed in data/form_answers.json are eligible for autofill.')
    answers_path=ROOT/'data'/'form_answers.json'
    answers=json.loads(answers_path.read_text()) if answers_path.exists() else {}
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=False)
        context=browser.new_context(accept_downloads=False)
        page=context.new_page();page.goto(url,wait_until='domcontentloaded',timeout=45000)
        for label,value in answers.items():
            if not isinstance(value,str) or not value.strip():continue
            try:
                loc=page.get_by_label(label,exact=True)
                if loc.count()==1 and loc.first.is_visible():
                    tag=loc.first.evaluate('(el)=>el.tagName.toLowerCase()')
                    if tag in ('input','textarea'):loc.fill(value,timeout=2000);print('Filled:',label)
            except Exception as e:print('Skipped:',label,type(e).__name__)
        print('Browser open. Review everything and submit MANUALLY if approved. This program never clicks Submit.')
        input('Press ENTER to close browser (do not close until finished reviewing)...')
        browser.close()


def main():
    a=argparse.ArgumentParser(description='Review-before-submission job application assistant')
    sub=a.add_subparsers(dest='cmd',required=True)
    for name in ('init','rank','export'):sub.add_parser(name)
    p=sub.add_parser('add');p.add_argument('--company',required=True);p.add_argument('--market',required=True);p.add_argument('--title',required=True);p.add_argument('--url',required=True);p.add_argument('--description',default='');p.add_argument('--eligibility',default='Unverified')
    for name in ('show','tailor','browser'):
        p=sub.add_parser(name);p.add_argument('id',type=int)
    p=sub.add_parser('status');p.add_argument('id',type=int);p.add_argument('state',choices=STATES);p.add_argument('--evidence',default='')
    args=a.parse_args()
    try:
        if args.cmd=='init':init()
        elif args.cmd=='add':add(args.company,args.market,args.title,args.url,args.description,args.eligibility)
        elif args.cmd=='rank':rank()
        elif args.cmd=='show':show(args.id)
        elif args.cmd=='tailor':tailor(args.id)
        elif args.cmd=='browser':browser(args.id)
        elif args.cmd=='status':transition(args.id,args.state,args.evidence)
        elif args.cmd=='export':export()
    except (ValueError,sqlite3.Error) as e:print('Error:',e,file=sys.stderr);sys.exit(1)

if __name__=='__main__':main()
