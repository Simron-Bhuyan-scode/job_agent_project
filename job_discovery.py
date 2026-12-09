"""Import public job listings from official Greenhouse/Lever JSON feeds.

This module does not scrape application forms, log in, or submit applications.
"""
import html
import json
import re
from urllib.parse import quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

def plain(value):
    value = re.sub(r"<[^>]*>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def fetch_json(url):
    req = Request(url, headers={"User-Agent": "JobAgentResearch/1.0", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=20) as response:
            if response.status != 200:
                raise RuntimeError("Job feed returned HTTP " + str(response.status))
            return json.load(response)
    except HTTPError as exc:
        raise RuntimeError(f"Job board returned HTTP {exc.code}. Verify the official board identifier; example tokens are not real boards.") from exc
    except URLError as exc:
        raise RuntimeError(f"Cannot reach job board: {exc.reason}") from exc

def collect(provider, board):
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", board):
        raise ValueError("Board identifier must contain only letters, numbers, _ or -")
    if provider == "greenhouse":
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
        url = "https://api.lever.co/v0/postings/" + quote(board) + "?mode=json"
        raw = fetch_json(url)
        return [{
            "title": j.get("text", ""),
            "url": j.get("hostedUrl", ""),
            "description": plain(j.get("descriptionPlain") or j.get("description", "")),
            "requisition": str(j.get("id", "")),
            "location": (j.get("categories") or {}).get("location", ""),
        } for j in raw]
    raise ValueError("Supported providers: greenhouse, lever")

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
