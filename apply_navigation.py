"""Navigate from official vacancy page to account registration without submitting."""
import re

APPLY_LABEL = re.compile(r"^\s*(apply now|apply for this job|apply for job|apply)\s*$", re.I)
REGISTER_LABEL = re.compile(
    r"^\s*(register|register now|create account|create an account|new user\??|sign up)\s*$", re.I
)

def _normalise(value):
    return re.sub(r"\s+", " ", value or "").strip().casefold()

def _is_open(page):
    try:
        return page is not None and not page.is_closed()
    except Exception:
        return False

def open_pages(context):
    try:
        return [page for page in context.pages if _is_open(page)]
    except Exception:
        return []

def _candidate_info(element):
    return element.evaluate("""el => {
        const text = (el.innerText || el.textContent || '').trim();
        const parent = el.closest('main, article, footer, header, nav');
        return {
            tag: el.tagName.toLowerCase(),
            text,
            aria: el.getAttribute('aria-label') || '',
            title: el.getAttribute('title') || '',
            href: el.href || el.getAttribute('href') || '',
            cls: typeof el.className === 'string' ? el.className : '',
            id: el.id || '',
            region: parent ? parent.tagName.toLowerCase() : ''
        };
    }""")

def _apply_score(info):
    label = _normalise(info.get("aria") or info.get("text") or info.get("title"))
    score = 0
    if label == "apply now":
        score += 20
    elif label == "apply for this job":
        score += 18
    elif label == "apply for job":
        score += 16
    elif label == "apply":
        score += 8
    href = (info.get("href") or "").lower()
    if href and any(word in href for word in ("apply", "application", "jobapplication")):
        score += 5
    if info.get("region") in ("main", "article"):
        score += 3
    if info.get("region") in ("footer", "nav"):
        score -= 5
    return score

def _select_apply_candidate(candidates):
    if not candidates:
        return None
    dedup = {}
    for item in candidates:
        info = item["info"]
        key = (_normalise(info.get("aria") or info.get("text") or info.get("title")),
               (info.get("href") or "").split("#", 1)[0])
        old = dedup.get(key)
        if old is None or _apply_score(info) > _apply_score(old["info"]):
            dedup[key] = item
    items = sorted(dedup.values(), key=lambda x: _apply_score(x["info"]), reverse=True)
    if len(items) == 1:
        return items[0]
    top, second = items[0], items[1]
    if _apply_score(top["info"]) >= 18 and _apply_score(top["info"]) - _apply_score(second["info"]) >= 5:
        return top
    return None

def _visible_ctas(context, matcher, limit=250):
    found = []
    for target in open_pages(context):
        try:
            locator = target.locator("a, button, [role='button'], [role='link']")
            for i in range(min(locator.count(), limit)):
                element = locator.nth(i)
                try:
                    if not element.is_visible():
                        continue
                    info = _candidate_info(element)
                    label = info.get("aria") or info.get("text") or info.get("title")
                    if matcher.fullmatch((label or "").strip()):
                        found.append({"page": target, "element": element, "info": info})
                except Exception:
                    continue
        except Exception:
            continue
    return found

def _diagnose_tabs(context, prefix="Browser tabs"):
    pages = open_pages(context)
    print(prefix + f" ({len(pages)} open):")
    for i, tab in enumerate(pages):
        try:
            print(f"  [{i}] {tab.url}")
        except Exception:
            print(f"  [{i}] URL unavailable")
    return pages

def _resolve_page(context, preferred=None):
    pages = open_pages(context)
    if _is_open(preferred):
        # Prefer the new/current tab when one appeared after the original page.
        if pages and pages[-1] is not preferred:
            return pages[-1]
        return preferred
    return pages[-1] if pages else None

def advance_to_application(page, context):
    """Click a unique/high-confidence Apply CTA and return a live tab."""
    page = _resolve_page(context, page)
    if page is None:
        print("No open browser tab is available for Apply navigation.")
        return None
    candidates = _visible_ctas(context, APPLY_LABEL)
    selected = _select_apply_candidate(candidates)
    if selected is None:
        print(f"Found {len(candidates)} visible Apply controls. No unique high-confidence CTA; refusing to guess.")
        for item in candidates[:8]:
            info = item["info"]
            print("  Candidate:", info.get("text"), "|", info.get("tag"), "|", info.get("href"))
        return page
    target, button = selected["page"], selected["element"]
    before = set(open_pages(context))
    source_url = target.url
    try:
        button.click(timeout=7000)
        try:
            target.wait_for_timeout(2500)
        except Exception:
            pass
    except Exception as exc:
        print("Apply navigation click reported:", type(exc).__name__)
    pages = open_pages(context)
    new_pages = [p for p in pages if p not in before]
    # Prefer an actual popup/tab; otherwise use the original page if it survived.
    next_page = new_pages[-1] if new_pages else _resolve_page(context, target)
    if next_page is None:
        print("The Apply action closed the browser tab and no replacement tab appeared.")
        _diagnose_tabs(context)
        return None
    try:
        next_page.wait_for_load_state("domcontentloaded", timeout=6000)
    except Exception:
        pass
    _diagnose_tabs(context, "Tabs after Apply")
    try:
        print("Apply destination:", next_page.url, "| source:", source_url)
    except Exception:
        print("Apply action returned a live tab; URL unavailable.")
    return next_page

def _find_registration_form(page):
    if not _is_open(page):
        return False
    try:
        return page.locator('input[type="password"]').count() >= 2
    except Exception:
        return False

def advance_to_registration(page, context):
    """Detect account form or follow clear Create Account link; can inspect all frames via Gemini."""
    page = _resolve_page(context, page)
    if page is None:
        print("No live tab available for account registration.")
        return None
    if _find_registration_form(page):
        print("Registration form detected.")
        return page

    candidates = _visible_ctas(context, REGISTER_LABEL, limit=180)
    candidates = [
        item for item in candidates
        if item["info"].get("tag") == "a"
        or "create" in _normalise(item["info"].get("text"))
        or "new user" in _normalise(item["info"].get("text"))
        or "sign up" in _normalise(item["info"].get("text"))
    ]
    selected = _select_apply_candidate(candidates)
    if selected is None:
        try:
            from gemini_navigation import build_candidates, choose_account_candidate
            page_candidates = build_candidates(page)
            print(f"Gemini navigation inspected {len(page_candidates)} visible controls on {page.url}")
            suggestion = choose_account_candidate(page, page_candidates)
            if suggestion:
                live_pages = open_pages(context)
                target_page = _resolve_page(context, page)
                if target_page is None:
                    print("No live tab remained after Gemini selection.")
                    return None
                # The chosen candidate includes frame and selector index from the current scan.
                frame_index = suggestion["frame_index"]
                if frame_index >= len(target_page.frames):
                    print("Gemini candidate frame is no longer available; refusing stale click.")
                    return target_page
                frame = target_page.frames[frame_index]
                if frame.is_detached():
                    print("Gemini candidate frame detached; refusing stale click.")
                    return target_page
                selector = "a, button, [role='button'], [role='link'], [tabindex], [onclick]"
                elements = frame.locator(selector)
                if suggestion["element_index"] >= elements.count():
                    print("Gemini candidate element changed; refusing stale click.")
                    return target_page
                element = elements.nth(suggestion["element_index"])
                live_label = (element.get_attribute("aria-label") or
                              element.inner_text(timeout=500) or "").strip()
                from gemini_navigation import SAFE_CREATE, DENY
                if not DENY.search(live_label) and SAFE_CREATE.search(live_label):
                    selected = {"page": target_page, "element": element,
                                "info": {"text": live_label, "tag": "LLM-selected"}}
        except Exception as exc:
            print("Gemini-assisted registration selection not available:", type(exc).__name__, str(exc)[:220])

    if selected is None:
        _diagnose_tabs(context, "Tabs available for registration")
        print("No unique Create Account/Register link was identified; no click performed.")
        return _resolve_page(context, page)

    target = selected["page"]
    if not _is_open(target):
        target = _resolve_page(context, page)
        if target is None:
            return None
        print("Selected tab closed before navigation; refusing stale element click.")
        return target
    element = selected["element"]
    before = set(open_pages(context))
    try:
        element.click(timeout=7000)
        try:
            target.wait_for_timeout(1500)
        except Exception:
            pass
    except Exception as exc:
        print("Registration navigation click reported:", type(exc).__name__)
    pages = open_pages(context)
    new_pages = [p for p in pages if p not in before]
    result = new_pages[-1] if new_pages else _resolve_page(context, target)
    _diagnose_tabs(context, "Tabs after Create Account navigation")
    if result and _find_registration_form(result):
        print("Registration form detected.")
    return result
