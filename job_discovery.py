"""Import jobs from public Greenhouse/Lever feeds and robots-checked public career pages.

Workday discovery uses employer-published sitemaps; Dell discovery reads only its
public Oracle Candidate Experience search/detail HTML. No private APIs, logins,
challenge bypasses, or application submissions are performed.
"""
import html
import json
import re
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from functools import lru_cache
import urllib.robotparser
from urllib.parse import quote, urlsplit, urljoin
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

@lru_cache(maxsize=16)
def workday_robots_parser(host):
    """Fetch and cache robots.txt; fail closed on any network or HTTP error."""
    robots_url = "https://" + host + "/robots.txt"
    request = Request(robots_url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=15) as response:
            if response.status != 200:
                raise RuntimeError("robots.txt returned HTTP " + str(response.status))
            content = response.read().decode("utf-8", errors="replace")
    except HTTPError as exc:
        raise RuntimeError(
            f"Could not read robots.txt for {host}: HTTP {exc.code}; refusing automated discovery."
        ) from exc
    except URLError as exc:
        reason = getattr(exc, "reason", exc)
        reason_text = f"{type(reason).__name__}: {reason}"
        raise RuntimeError(
            f"Could not read robots.txt for {host}: {reason_text}; refusing automated discovery."
        ) from exc
    except Exception as exc:
        reason_text = f"{type(exc).__name__}: {exc}"
        raise RuntimeError(
            f"Could not read robots.txt for {host}: {reason_text}; refusing automated discovery."
        ) from exc
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(robots_url)
    parser.parse(content.splitlines())
    return parser

def workday_robots_allows(host, endpoint_path):
    """Check an individual sitemap or job page against the employer's robots policy."""
    parser = workday_robots_parser(host)
    target = "https://" + host + endpoint_path
    if not parser.can_fetch(USER_AGENT, target):
        raise RuntimeError("Workday robots.txt does not allow this public page; skipped it.")
    return True

def fetch_text(url, accept="text/html,application/xhtml+xml,application/xml"):
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    try:
        with urlopen(request, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError("Public career page returned HTTP " + str(response.status))
            return response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
    except HTTPError as exc:
        if exc.code in (403, 418, 429):
            raise RuntimeError(f"Public career page returned HTTP {exc.code}; stopped without bypassing the restriction.") from exc
        raise RuntimeError(f"Public career page returned HTTP {exc.code}.") from exc
    except URLError as exc:
        raise RuntimeError(f"Cannot reach public career page: {exc.reason}") from exc

def workday_sitemap_urls(sitemap_url, host, site_path, limit=500, max_sitemaps=8):
    """Read same-host sitemap URL sets/indexes, staying inside an allowed career site."""
    from collections import deque
    queued = deque([sitemap_url])
    seen_sitemaps = set()
    job_urls = []
    allowed_prefix = "/" + site_path.strip("/") + "/"
    while queued and len(job_urls) < limit and len(seen_sitemaps) < max_sitemaps:
        current = queued.popleft()
        if current in seen_sitemaps:
            continue
        seen_sitemaps.add(current)
        parsed = urlsplit(current)
        if parsed.scheme != "https" or parsed.hostname != host or parsed.username or parsed.password:
            continue
        if not parsed.path.startswith(allowed_prefix):
            continue
        workday_robots_allows(host, parsed.path)
        xml_text = fetch_text(current, accept="application/xml,text/xml")
        try:
            root = ET.fromstring(xml_text)
        except ET.ParseError as exc:
            raise RuntimeError("Employer sitemap was not valid XML.") from exc
        root_type = root.tag.rsplit("}", 1)[-1].lower()
        if root_type == "sitemapindex":
            for node in root.findall(".//{*}loc"):
                child = (node.text or "").strip()
                if child and child not in seen_sitemaps and len(seen_sitemaps) + len(queued) < max_sitemaps:
                    queued.append(child)
        elif root_type == "urlset":
            for node in root.findall("./{*}url/{*}loc"):
                candidate = (node.text or "").strip()
                parsed_candidate = urlsplit(candidate)
                if (
                    parsed_candidate.scheme == "https"
                    and parsed_candidate.hostname == host
                    and parsed_candidate.path.startswith(allowed_prefix)
                    and candidate not in job_urls
                ):
                    job_urls.append(candidate)
                    if len(job_urls) >= limit:
                        break
    return job_urls

class _JobPostingHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._jsonld = False
        self._script_chunks = []
        self._current = []
        self.title_parts = []
        self._in_title = False
        self.meta = {}

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag.lower() == "script" and "ld+json" in attrs.get("type", "").lower():
            self._jsonld = True
            self._current = []
        elif tag.lower() == "title":
            self._in_title = True
        elif tag.lower() == "meta":
            key = (attrs.get("property") or attrs.get("name") or "").casefold()
            if key in {"description", "og:title", "og:description"}:
                self.meta[key] = attrs.get("content", "")

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self._jsonld:
            self._script_chunks.append("".join(self._current))
            self._current = []
            self._jsonld = False
        elif tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._jsonld:
            self._current.append(data)
        if self._in_title:
            self.title_parts.append(data)

def _walk_jsonld(value):
    if isinstance(value, list):
        for item in value:
            yield from _walk_jsonld(item)
    elif isinstance(value, dict):
        kind = value.get("@type", [])
        kinds = [kind] if isinstance(kind, str) else kind
        if any(str(item).casefold() == "jobposting" for item in kinds):
            yield value
        if "@graph" in value:
            yield from _walk_jsonld(value["@graph"])

def _schema_location(value):
    if isinstance(value, list):
        return "; ".join(filter(None, (_schema_location(item) for item in value)))
    if not isinstance(value, dict):
        return str(value or "")
    address = value.get("address", value)
    if isinstance(address, list):
        return "; ".join(filter(None, (_schema_location(item) for item in address)))
    if isinstance(address, dict):
        fields = (
            address.get("addressLocality"),
            address.get("addressRegion"),
            address.get("addressCountry"),
        )
        return ", ".join(str(item) for item in fields if item)
    return str(address or "")

def extract_workday_job_page(page_html, page_url):
    """Extract a JobPosting schema only; generic career pages are ignored."""
    parser = _JobPostingHTML()
    parser.feed(page_html)
    for chunk in parser._script_chunks:
        try:
            data = json.loads(chunk.strip())
        except (json.JSONDecodeError, TypeError):
            continue
        for item in _walk_jsonld(data):
            identifier = item.get("identifier", "")
            if isinstance(identifier, dict):
                identifier = identifier.get("value") or identifier.get("name") or ""
            locations = _schema_location(item.get("jobLocation") or item.get("jobLocationType") or "")
            return {
                "title": plain(item.get("title") or item.get("name") or " ").strip(),
                "url": item.get("url") or page_url,
                "description": plain(item.get("description") or ""),
                "requisition": str(identifier or ""),
                "location": locations,
                "description_status": "sitemap_jobposting",
            }
    return None

class _AnchorHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hrefs = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == 'a':
            href = dict(attrs).get('href', '')
            if href:
                self.hrefs.append(href)

def parse_dell_oracle_board(board_url):
    '''Accept only Dell's official public Oracle Candidate Experience search page.'''
    parsed = urlsplit(board_url)
    if parsed.scheme != 'https' or parsed.hostname != 'enterpriseplatform.dell.com' or parsed.username or parsed.password:
        raise ValueError('Dell Oracle board must use Dell official HTTPS enterpriseplatform.dell.com host.')
    expected = '/hcmUI/CandidateExperience/en/sites/careers/jobs'
    if parsed.path.rstrip('/') != expected:
        raise ValueError('Dell Oracle board must be the public /en/sites/careers/jobs search page.')
    return {'host': parsed.hostname, 'path': parsed.path, 'url': board_url,
            'job_prefix': '/hcmUI/CandidateExperience/en/sites/careers/job/'}

def collect_dell_oracle_public_pages(board_url, limit=100, search_text=''):
    '''Read links exposed by Dell public search HTML; never call undocumented Oracle APIs.'''
    config = parse_dell_oracle_board(board_url)
    cap = max(1, min(int(limit), 200))
    workday_robots_allows(config['host'], config['path'])
    listing_html = fetch_text(config['url'])
    anchors = _AnchorHTML()
    anchors.feed(listing_html)
    job_urls = []
    for href in anchors.hrefs:
        candidate = urljoin(config['url'], href)
        parsed = urlsplit(candidate)
        suffix = parsed.path[len(config['job_prefix']):].strip('/') if parsed.path.startswith(config['job_prefix']) else ''
        if parsed.scheme == 'https' and parsed.hostname == config['host'] and re.fullmatch(r'[A-Za-z0-9_-]+', suffix) and candidate not in job_urls:
            job_urls.append(candidate)
            if len(job_urls) >= cap:
                break
    if not job_urls:
        raise RuntimeError('Dell public search HTML did not expose job-detail links. No undocumented Oracle API was attempted; use the official career search manually.')
    results = []
    for page_url in job_urls:
        parsed = urlsplit(page_url)
        try:
            workday_robots_allows(config['host'], parsed.path)
            job = extract_workday_job_page(fetch_text(page_url), page_url)
        except RuntimeError:
            continue
        if not job or not job.get('title'):
            continue
        if search_text and search_text.casefold() not in (job.get('location', '') + ' ' + job.get('title', '') + ' ' + job.get('description', '')).casefold():
            continue
        results.append(job)
        if len(results) >= cap:
            break
        time.sleep(0.35)
    return results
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
    if provider == "oracle_ce":
        return collect_dell_oracle_public_pages(board, limit=limit, search_text=search_text)
    if provider == "workday":
        config = parse_workday_board(board)
        cap = max(1, min(int(limit), 500))
        sitemap_url = "https://" + config["host"] + "/" + quote(config["site"], safe="") + "/siteMap.xml"
        sitemap_path = urlsplit(sitemap_url).path
        urls = workday_sitemap_urls(
            sitemap_url, config["host"], config["site"], limit=min(cap * 4, 500)
        )
        results = []
        for page_url in urls:
            parsed_page = urlsplit(page_url)
            try:
                workday_robots_allows(config["host"], parsed_page.path)
                page_html = fetch_text(page_url)
                job = extract_workday_job_page(page_html, page_url)
            except RuntimeError:
                # Leave a denied/inaccessible page out; do not try another endpoint.
                continue
            if not job or not job["title"]:
                continue
            if search_text and str(search_text).casefold() not in (
                job["location"] + " " + job["title"] + " " + job["description"]
            ).casefold():
                continue
            results.append(job)
            if len(results) >= cap:
                break
            time.sleep(0.35)
        return results
    raise ValueError("Supported providers: greenhouse, lever, workday, oracle_ce")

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
            if provider not in {"greenhouse", "lever", "workday", "oracle_ce"}:
                raise ValueError(f"Unsupported provider on ATS board CSV line {line_number}: {provider}")
            if provider == "workday":
                parse_workday_board(board)
            elif provider == "oracle_ce":
                parse_dell_oracle_board(board)
            elif not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", board):
                raise ValueError(f"Invalid board identifier on ATS board CSV line {line_number}")
            rows.append({"company": company, "market": market, "provider": provider, "board": board})
    return rows
