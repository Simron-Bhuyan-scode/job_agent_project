"""Import public job listings from official Greenhouse/Lever feeds and public Workday career pages.

Workday CXS is an undocumented endpoint used by the employer's own public careers page;
it is read-only, subject to robots.txt, and may change or block automated requests.
This module never logs in, bypasses protection, or submits applications.
"""
import html
import json
import re
import time
import urllib.robotparser
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

USER_AGENT = "JobAgentResearch/1.0"

def plain(value):
    value = re.sub(r"<[^>]*>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def fetch_json(url):
    req = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urlopen(req, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError("Job feed returned HTTP " + str(response.status))
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Job board returned HTTP {exc.code}. Verify the official board identifier.") from exc
    except URLError as exc:
        raise RuntimeError(f"Cannot reach job board: {exc.reason}") from exc

def fetch_json_post(url, payload):
    req = Request(url, data=json.dumps(payload).encode("utf-8"), method="POST", headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
        "Content-Type": "application/json",
    })
    try:
        with urlopen(req, timeout=25) as response:
            if response.status != 200:
                raise RuntimeError("Workday career site returned HTTP " + str(response.status))
            return json.load(response)
    except HTTPError as exc:
        if exc.code in (403, 418, 429):
            raise RuntimeError(f"Workday career site returned HTTP {exc.code}; stopped without attempting to bypass its protection.") from exc
        raise RuntimeError(f"Workday career site returned HTTP {exc.code}; verify the site path.") from exc
    except URLError as exc:
        raise RuntimeError(f"Cannot reach Workday career site: {exc.reason}") from exc

def parse_workday_board(board_url):
    """Read tenant, shard, site and locale from a first-party public Workday URL."""
    parsed = urlsplit(board_url)
    host = (parsed.hostname or "").lower()
    match = re.fullmatch(r"([a-z0-9-]+)\.(wd[0-9]+)\.myworkdayjobs\.com", host)
    if parsed.scheme != "https" or not match or parsed.username or parsed.password:
        raise ValueError("Workday board must be an HTTPS URL on *.myworkdayjobs.com copied from the employer's careers page.")
    parts = [part for part in parsed.path.split("/") if part]
    locale = "en-US"
    if parts and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", parts[0]):
        locale, parts = parts[0], parts[1:]
    if len(parts) != 1 or not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", parts[0]):
        raise ValueError("Workday URL must identify exactly one public careers site, such as /External.")
    tenant, site = match.group(1), parts[0]
    base = f"https://{host}/wday/cxs/{tenant}/{quote(site, safe='')}"
    return {
        "host": host,
        "tenant": tenant,
        "site": site,
        "locale": locale,
        "base": base,
        "jobs_url": base + "/jobs",
    }

def workday_robots_allows(host, endpoint_path):
    """Fail closed when robots.txt cannot be fetched or disallows the CXS path."""
    robots_url = "https://" + host + "/robots.txt"
    request = Request(robots_url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=15) as response:
            if response.status != 200:
                raise RuntimeError("robots.txt returned HTTP " + str(response.status))
            content = response.read().decode("utf-8", errors="replace")
    except Exception as exc:
        raise RuntimeError("Could not read Workday robots.txt; refusing automated discovery.") from exc
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(robots_url)
    parser.parse(content.splitlines())
    if not parser.can_fetch(USER_AGENT, "https://" + host + endpoint_path):
        raise RuntimeError("Workday robots.txt does not allow this job-feed endpoint; skipped this board.")
    return True

def collect(provider, board, limit=100, search_text=''):
    if provider == "greenhouse":
        if not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", board):
            raise ValueError("Greenhouse board identifier must contain only letters, numbers, _ or -")
        url = "https://boards-api.greenhouse.io/v1/boards/" + quote(board) + "/jobs?content=true"
        raw = fetch_json(url)
        jobs = raw.get("jobs", [])
        return [{
            "title": j.get("title", ""),
            "url": j.get("absolute_url", ""),
            "description": plain(j.get("content", "")),
            "requisition": str(j.get("id", "")),
            "location": (j.get("location") or {}).get("name", ""),
        } for j in jobs]
    if provider == "lever":
        if not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", board):
            raise ValueError("Lever board identifier must contain only letters, numbers, _ or -")
        url = "https://api.lever.co/v0/postings/" + quote(board) + "?mode=json"
        raw = fetch_json(url)
        return [{
            "title": j.get("text", ""),
            "url": j.get("hostedUrl", ""),
            "description": plain(j.get("descriptionPlain") or j.get("description", "")),
            "requisition": str(j.get("id", "")),
            "location": (j.get("categories") or {}).get("location", ""),
        } for j in raw]
    if provider == "workday":
        config = parse_workday_board(board)
        workday_robots_allows(config["host"], urlsplit(config["jobs_url"]).path)
        cap = max(1, min(int(limit), 500))
        results = []
        offset = 0
        while len(results) < cap:
            page_limit = min(20, cap - len(results))
            payload = {
                "appliedFacets": {},
                "limit": page_limit,
                "offset": offset,
                "searchText": str(search_text or ""),
            }
            raw = fetch_json_post(config["jobs_url"], payload)
            postings = raw.get("jobPostings") or []
            if not postings:
                break
            for posting in postings:
                external_path = str(posting.get("externalPath") or "")
                if not external_path.startswith("/") or external_path.startswith("//"):
                    continue
                detail_url = config["base"] + external_path
                description = plain(
                    posting.get("jobDescription")
                    or posting.get("jobDescriptionPlain")
                    or posting.get("description")
                    or ""
                )
                detail_status = "listing_description" if description else "detail_not_loaded"
                requisition = str(posting.get("jobReqId") or (posting.get("bulletFields") or [""])[0])
                try:
                    detail = fetch_json(detail_url)
                    info = detail.get("jobPostingInfo") or {}
                    description = plain(
                        info.get("jobDescription")
                        or info.get("jobDescriptionPlain")
                        or info.get("description")
                        or info.get("descriptionPlain")
                        or description
                    )
                    requisition = str(info.get("jobReqId") or requisition)
                    detail_status = "detail_ok" if description else "detail_empty"
                except RuntimeError as exc:
                    # Keep a listing lead, but expose why the description is missing.
                    detail_status = "detail_error: " + str(exc)[:180]
                public_url = (
                    "https://" + config["host"] + "/" + config["locale"] + "/"
                    + quote(config["site"], safe="") + external_path
                )
                results.append({
                    "title": posting.get("title", ""),
                    "url": public_url,
                    "description": description,
                    "description_status": detail_status,
                    "requisition": requisition,
                    "location": posting.get("locationsText", "") or posting.get("location", ""),
                })
                if len(results) >= cap:
                    break
                time.sleep(0.12)
            offset += len(postings)
            if len(postings) < page_limit:
                break
        return results
    raise ValueError("Supported providers: greenhouse, lever, workday")

def matches_market(location, market):
    """Conservative location filter. Unknown location is not silently accepted."""
    aliases = {
        "Singapore": ("singapore",),
        "Malaysia": ("malaysia", "kuala lumpur", "penang", "cyberjaya", "selangor"),
        "Japan": ("japan", "tokyo", "osaka", "kyoto"),
        "Hong Kong": ("hong kong",),
        "New York, USA": ("new york", "nyc"),
        "Switzerland": ("switzerland", "zurich", "zürich", "geneva", "lausanne", "basel", "bern"),
    }
    return any(term in location.lower() for term in aliases.get(market, (market.lower(),)))

def relevant_title(title):
    return any(term in title.lower() for term in (
        "software", "backend", "back-end", "platform", "machine learning",
        "data engineer", "data scientist", "research engineer",
        "artificial intelligence", " ai ", "ml engineer", "intern",
    ))

def load_board_config(path):
    """Read only explicitly enabled employer boards from a local CSV."""
    import csv
    from pathlib import Path
    path = Path(path)
    if not path.is_file():
        raise ValueError(
            "ATS board configuration not found: " + str(path)
            + ". Copy data/ats_boards.example.csv to data/ats_boards.csv and review its entries."
        )
    with path.open(newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        required = {"company", "market", "provider", "board", "enabled"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("ATS board CSV requires columns: company,market,provider,board,enabled")
        rows = []
        for line_number, row in enumerate(reader, start=2):
            enabled = str(row.get("enabled", "")).strip().casefold() in {"1", "true", "yes", "y"}
            if not enabled:
                continue
            company = str(row.get("company", "")).strip()
            market = str(row.get("market", "")).strip()
            provider = str(row.get("provider", "")).strip().casefold()
            board = str(row.get("board", "")).strip()
            if not company or not market or not board:
                continue
            if provider not in {"greenhouse", "lever", "workday"}:
                raise ValueError(f"Unsupported provider on ATS board CSV line {line_number}: {provider}")
            if provider == "workday":
                parse_workday_board(board)
            elif not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", board):
                raise ValueError(f"Invalid board identifier on ATS board CSV line {line_number}")
            rows.append({"company": company, "market": market, "provider": provider, "board": board})
    return rows
