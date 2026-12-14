"""Local, human-reviewed job application assistant. Python 3.11+."""
import argparse, csv, datetime as dt, json, os, re, sqlite3, sys
from pathlib import Path
from urllib.parse import urlparse

ROOT=Path(__file__).resolve().parent
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / '.env', override=False)
except ImportError:
    pass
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



def discover(provider, board, company, market, limit=100):
    """Import relevant, location-matched public postings for human review."""
    from job_discovery import collect, matches_market, relevant_title
    if limit < 1 or limit > 500:
        raise ValueError('Limit must be between 1 and 500')
    jobs = collect(provider, board, limit=limit, search_text=(market if provider in {'workday', 'oracle_ce'} else ''))
    inserted = 0
    skipped = 0
    descriptions_saved = 0
    description_missing = 0
    enriched = 0
    with conn() as c:
        for job in jobs:
            if inserted >= limit:
                break
            if not relevant_title(job['title']) or not matches_market(job['location'], market):
                skipped += 1
                continue
            url = job['url']
            parsed = urlparse(url)
            if parsed.scheme != 'https' or not parsed.hostname:
                skipped += 1
                continue
            existing = c.execute('SELECT id, description FROM jobs WHERE url=?', (url,)).fetchone()
            description = job.get('description', '') or ''
            if existing:
                # Re-discovery can enrich an earlier title-only listing when a
                # subsequent detail fetch succeeds; never overwrite good text
                # with an empty/failed detail response.
                if description and not (existing['description'] or '').strip():
                    c.execute('UPDATE jobs SET description=?, notes=? WHERE id=?',
                        (description, 'Refreshed from public ' + provider + ' board ' + board + '; location: ' + job['location']
                         + '; description status: ' + job.get('description_status', ''), existing['id']))
                    descriptions_saved += 1
                    enriched += 1
                else:
                    skipped += 1
                continue
            if description:
                descriptions_saved += 1
            else:
                description_missing += 1
            detail_status = job.get('description_status', '')
            note = 'Discovered from public ' + provider + ' board ' + board + '; location: ' + job['location']
            if detail_status:
                note += '; description status: ' + detail_status
            c.execute('INSERT INTO jobs(company,market,title,url,requisition,description,eligibility,notes) VALUES (?,?,?,?,?,?,?,?)',
                (company,market,job['title'],url,job['requisition'],description,
                 'Not verified: check work authorisation, graduation date, experience and language',
                 note))
            inserted += 1
    print(f'Imported {inserted} jobs for {company} ({market}); skipped {skipped} unmatched or duplicate postings.')
    print(f'Job descriptions saved: {descriptions_saved}; missing: {description_missing}; existing listings enriched: {enriched}.')
    print('These are leads, not confirmed eligible jobs. Review each vacancy before applying.')

def discover_batch(config_path=None, limit_per_board=100):
    """Discover from each explicitly verified public ATS board in a local registry."""
    if limit_per_board < 1 or limit_per_board > 500:
        raise ValueError("Limit per board must be between 1 and 500.")
    from job_discovery import load_board_config
    config = Path(config_path) if config_path else ROOT / "data" / "ats_boards.csv"
    if not config.is_absolute():
        config = ROOT / config
    boards = load_board_config(config)
    if not boards:
        print("No enabled, verified ATS boards configured. No jobs were fetched.")
        return
    total = 0
    for board in boards:
        print(f"\\nDiscovering {board['company']} ({board['market']}) via {board['provider']}...")
        try:
            discover(board["provider"], board["board"], board["company"], board["market"], limit_per_board)
            total += 1
        except (ValueError, RuntimeError) as exc:
            print("Skipped board:", board["company"], "-", exc)
    print(f"Batch discovery finished: {total}/{len(boards)} boards processed.")
    print("Imported postings are leads only; verify opening status, requirements and work authorisation manually.")


def match_jobs(limit=50, minimum_score=0, market=None):
    """Rank stored jobs against the verified local profile and print evidence."""
    from job_matching import rank_jobs
    profile_path = ROOT / "data" / "candidate_profile.json"
    if not profile_path.is_file():
        raise ValueError("Candidate profile missing. Run python agent.py build-profile first.")
    try:
        profile = json.loads(profile_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Could not read candidate_profile.json: " + str(exc)) from exc
    with conn() as c:
        jobs = [dict(row) for row in c.execute("SELECT * FROM jobs").fetchall()]
        ranked = rank_jobs(jobs, profile, market=market, minimum_score=minimum_score, limit=limit)
        for job, result in ranked:
            c.execute("UPDATE jobs SET fit=? WHERE id=?", (result["technical"], job["id"]))
            reasons = "; ".join(result["reasons"][:2])
            print(
                f"#{job['id']:03d} {result['technical']:3d}/100 "
                f"{result['eligibility_status']} | {job['company']} | {job['title']}"
            )
            print("   " + reasons)
            if result["missing_skills"]:
                print("   Skills not evidenced in posting: " + ", ".join(result["missing_skills"][:5]))
    print(f"Ranked {len(ranked)} stored vacancies using the local candidate profile.")
    print("Scores measure technical keyword overlap, not hiring probability. Eligibility is separate; no job is auto-approved or submitted.")



def score(job):
    """Technical match only. Eligibility is a separate gate."""
    from eligibility import assess
    return assess(job)['technical']


def rank():
    from eligibility import assess
    with conn() as c:
        jobs=c.execute('SELECT * FROM jobs').fetchall()
        for j in jobs:
            result=assess(j)
            c.execute('UPDATE jobs SET fit=? WHERE id=?',(result['technical'],j['id']))
        reviewed=[]
        for j in jobs:
            result=assess(j)
            reviewed.append((j, result))
        reviewed.sort(key=lambda item: (item[1]['status'] != 'REVIEW_NEEDED', -item[1]['technical'], item[0]['id']))
        for j, result in reviewed[:50]:
            reason='; '.join(result['reasons'][:2])
            print(f"#{j['id']:03d} {result['technical']:3d}/100 {result['status']} | {j['company']} | {j['title']} | {reason}")
    print('Technical scores are heuristics, not ATS scores or hiring probabilities. BLOCKED means do not prioritise; REVIEW_NEEDED still requires eligibility checks.')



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
            from eligibility import assess
            screening = assess(j)
            if screening['status'] == 'BLOCKED':
                raise ValueError('Cannot approve a likely ineligible role: ' + '; '.join(screening['reasons']))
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
    """Associate the unchanged user-provided master PDF with a job."""
    import hashlib
    master = ROOT / 'data' / 'master_resume.pdf'
    if not master.is_file():
        raise ValueError('Place your original PDF at data/master_resume.pdf (file is not generated or modified).')
    if master.read_bytes()[:5] != b'%PDF-':
        raise ValueError('Master resume is not a valid PDF header.')
    digest = hashlib.sha256(master.read_bytes()).hexdigest()
    with conn() as c:
        job = c.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
        if not job:
            raise ValueError('Unknown job')
        c.execute('UPDATE jobs SET resume=? WHERE id=?', (str(master.relative_to(ROOT)), job_id))
        c.execute('INSERT INTO events(job_id,event,detail) VALUES (?,?,?)',
                  (job_id, 'MASTER_RESUME_SELECTED', 'SHA256 ' + digest))
    print('Using original unchanged PDF:', master)
    print('SHA256:', digest)
    print('No LaTeX or rewritten resume was generated. Review application before submission.')


def export():
    with conn() as c:
        rows=c.execute('SELECT * FROM jobs ORDER BY id').fetchall()
        out=ROOT/'outputs'/'application_tracker.csv'
        with open(out,'w',newline='',encoding='utf8') as f:
            w=csv.writer(f);w.writerow(rows[0].keys() if rows else ['id']);w.writerows([tuple(r) for r in rows])
        print('Exported',out)


def is_browser_profile_in_use_error(error):
    message=str(error).lower()
    return ("opening in existing browser session" in message
            or "profile is already in use" in message
            or "user data directory is already in use" in message)


def browser(job_id, attach_resume=False, interactive_mode=False):
    """Browser assist: fills a limited set of known fields; never clicks submit."""
    from playwright.sync_api import sync_playwright
    from datetime import datetime, timezone
    workflow_started_at = datetime.now(timezone.utc)
    with conn() as c:
        j=c.execute('SELECT * FROM jobs WHERE id=?',(job_id,)).fetchone()
        if not j:raise ValueError('Unknown job')
        url=j['url']
    if attach_resume:
        resume = ROOT / 'data' / 'master_resume.pdf'
        if not resume.is_file() or resume.read_bytes()[:5] != b'%PDF-':
            raise ValueError('Original PDF missing: data/master_resume.pdf')
    print('Opening',url,'\nOnly fields explicitly listed in data/form_answers.json are eligible for autofill.')
    answers_path=ROOT/'data'/'form_answers.json'
    answers=json.loads(answers_path.read_text()) if answers_path.exists() else {}
    with sync_playwright() as p:
        profile_dir = ROOT / '.browser_profile'
        profile_dir.mkdir(parents=True, exist_ok=True)
        try:
            context=p.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir), headless=False, accept_downloads=False)
        except Exception as exc:
            if is_browser_profile_in_use_error(exc):
                raise RuntimeError(
                    "The job-agent Chromium profile is already open in another process. "
                    "Close any existing 'Google Chrome for Testing' / job-agent browser window "
                    "and rerun this command. Do not delete .browser_profile or its lock files; "
                    "that profile stores your existing employer/Outlook session."
                ) from exc
            raise
        page=context.new_page();page.goto(url,wait_until='domcontentloaded',timeout=45000)
        from apply_navigation import advance_to_application, advance_to_registration
        page=advance_to_application(page,context)
        if page is not None and not page.is_closed():
            page=advance_to_registration(page,context)
        if page is None or page.is_closed():
            live_pages=[tab for tab in context.pages if not tab.is_closed()]
            page=live_pages[-1] if live_pages else None
        if page is None:
            raise RuntimeError('Apply navigation left no live browser tab; reopen the job page and inspect the browser tabs.')
        for label,value in answers.items():
            if not isinstance(value,str) or not value.strip():continue
            try:
                loc=page.get_by_label(label,exact=True)
                if loc.count()==1 and loc.first.is_visible():
                    tag=loc.first.evaluate('(el)=>el.tagName.toLowerCase()')
                    if tag in ('input','textarea'):loc.fill(value,timeout=2000);print('Filled:',label)
            except Exception as e:print('Skipped:',label,type(e).__name__)
        if attach_resume:
            # Only attach when exactly one file input exists; multiple uploads need human choice.
            file_inputs = page.locator('input[type="file"]')
            if file_inputs.count() == 1:
                try:
                    file_inputs.set_input_files(str(resume))
                    print('Attached original master PDF (unchanged). Verify attachment on the page.')
                except Exception as e:
                    print('Resume attachment requires manual action:', type(e).__name__)
            else:
                print('Found', file_inputs.count(), 'file inputs; attach the original PDF manually.')
        if interactive_mode:
            from form_assistant import interactive
            print('Navigate to Apply Now / registration in the browser, then return here.')
            interactive(page, ROOT, workflow_started_at)
        print('Browser open. Review all fields and attachments. Submit MANUALLY only after approval. This program never clicks Submit.')
        input('Press ENTER to close browser (do not close until finished reviewing)...')
        context.close()


def build_profile():
    from resume_intelligence import build_profile as build
    source = ROOT / 'data' / 'master_resume.pdf'
    destination = ROOT / 'data' / 'candidate_profile.json'
    profile = build(source, destination)
    print(f"Built local candidate profile with {len(profile['facts'])} evidence-backed facts.")
    print("Source PDF SHA256:", profile["source_sha256"])
    print("Private profile saved locally:", destination)
    print("Review it with: python agent.py show-profile")

def show_profile():
    from resume_intelligence import show_profile as show
    show(ROOT / 'data' / 'candidate_profile.json')

def test_local_llm():
    from local_llm import LocalLLM
    result = LocalLLM().chat_json(
        "Return only JSON with one key named status.",
        'Return {"status":"OLLAMA_OK"}',
        {"type":"object","properties":{"status":{"type":"string"}},"required":["status"]}
    )
    if result.get("status") != "OLLAMA_OK":
        raise RuntimeError("Unexpected local model response: " + repr(result))
    print("Local Ollama test: OLLAMA_OK")

def main():
    a=argparse.ArgumentParser(description='Review-before-submission job application assistant')
    sub=a.add_subparsers(dest='cmd',required=True)
    for name in ('init','rank','export','build-profile','show-profile','test-local-llm'):sub.add_parser(name)
    p=sub.add_parser('match',help='Rank saved vacancies against the verified candidate profile')
    p.add_argument('--market',default=None)
    p.add_argument('--min-score',type=int,default=0)
    p.add_argument('--limit',type=int,default=50)
    p=sub.add_parser('discover-batch',help='Fetch enabled official Greenhouse/Lever feeds from a local board registry')
    p.add_argument('--config',default='data/ats_boards.csv')
    p.add_argument('--limit-per-board',type=int,default=100)
    p=sub.add_parser('add');p.add_argument('--company',required=True);p.add_argument('--market',required=True);p.add_argument('--title',required=True);p.add_argument('--url',required=True);p.add_argument('--description',default='');p.add_argument('--eligibility',default='Unverified')
    p=sub.add_parser('discover')
    p.add_argument('--provider',required=True,choices=('greenhouse','lever','workday'))
    p.add_argument('--board',required=True,help='Official public ATS board identifier')
    p.add_argument('--company',required=True)
    p.add_argument('--market',required=True)
    p.add_argument('--limit',type=int,default=100)
    for name in ('show','tailor','browser'):
        p=sub.add_parser(name);p.add_argument('id',type=int)
        if name == 'browser':
            p.add_argument('--attach-resume', action='store_true', help='Attach unchanged master PDF if exactly one upload input exists')
            p.add_argument('--interactive', action='store_true', help='Scan and fill current page after manual navigation')
    p=sub.add_parser('status');p.add_argument('id',type=int);p.add_argument('state',choices=STATES);p.add_argument('--evidence',default='')
    args=a.parse_args()
    try:
        if args.cmd=='init':init()
        elif args.cmd=='add':add(args.company,args.market,args.title,args.url,args.description,args.eligibility)
        elif args.cmd=='rank':rank()
        elif args.cmd=='discover':discover(args.provider,args.board,args.company,args.market,args.limit)
        elif args.cmd=='discover-batch':discover_batch(args.config,args.limit_per_board)
        elif args.cmd=='match':
            if args.limit < 1 or args.limit > 500 or args.min_score < 0 or args.min_score > 100: raise ValueError('Limit must be 1-500 and minimum score 0-100')
            match_jobs(args.limit,args.min_score,args.market)
        elif args.cmd=='show':show(args.id)
        elif args.cmd=='tailor':tailor(args.id)
        elif args.cmd=='browser':browser(args.id,args.attach_resume,args.interactive)
        elif args.cmd=='status':transition(args.id,args.state,args.evidence)
        elif args.cmd=='export':export()
        elif args.cmd=='build-profile':build_profile()
        elif args.cmd=='show-profile':show_profile()
        elif args.cmd=='test-local-llm':test_local_llm()
    except (ValueError,sqlite3.Error,RuntimeError) as e:print('Error:',e,file=sys.stderr);sys.exit(1)

if __name__=='__main__':main()
