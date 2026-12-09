"""Navigate from official vacancy page to account registration without submitting."""
import re

APPLY_LABEL = re.compile(r"^\s*(apply now|apply for this job|apply for job|apply)\s*$", re.I)
REGISTER_LABEL = re.compile(
    r"^\s*(register|register now|create account|create an account|new user\??)\s*$", re.I
)

def _normalise(value):
    return re.sub(r"\s+", " ", value or "").strip().casefold()

def _candidate_info(element):
    return element.evaluate("""el => {
        const text = (el.innerText || el.textContent || '').trim();
        const parent = el.closest('main, article, footer, header, nav');
        return {
            tag: el.tagName.toLowerCase(),
            text,
            aria: el.getAttribute('aria-label') || '',
            title: el.getAttribute('title') || '',
            href: el.href || '',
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
    """Return a single high-confidence candidate, otherwise None."""
    if not candidates:
        return None
    # Deduplicate responsive/header/footer copies of the same CTA and destination.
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
    top_score, second_score = _apply_score(top["info"]), _apply_score(second["info"])
    if top_score >= 18 and top_score - second_score >= 5:
        return top
    return None

def _visible_ctas(context, matcher, limit=250):
    found = []
    for target in context.pages:
        # A combined selector visits each DOM node once, avoiding duplicate matches
        # caused by querying a, button and [role=button] independently.
        locator = target.locator("a, button, [role='button']")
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
    return found

def advance_to_application(page, context):
    """Click a unique/high-confidence Apply CTA; do not click account or submit controls."""
    candidates = _visible_ctas(context, APPLY_LABEL)
    selected = _select_apply_candidate(candidates)
    if selected is None:
        print(f"Found {len(candidates)} visible Apply controls. No unique high-confidence CTA; refusing to guess.")
        for item in candidates[:8]:
            info = item["info"]
            print("  Candidate:", info.get("text"), "|", info.get("tag"), "|", info.get("href"))
        return page
    target, button = selected["page"], selected["element"]
    before = set(context.pages)
    try:
        button.click(timeout=7000)
        try:
            target.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            target.wait_for_timeout(1200)
    except Exception as exc:
        print("Apply navigation requires review:", type(exc).__name__)
        return target
    opened = [p for p in context.pages if p not in before]
    next_page = opened[-1] if opened else target
    print("Clicked Apply CTA and opened:", next_page.url)
    return next_page

def advance_to_registration(page, context):
    """Detect account form, use rules first, Gemini fallback only for Create Account link."""
    try:
        if page.locator('input[type="password"]').count() >= 2:
            print("Registration form detected.")
            return page
    except Exception:
        pass
    candidates = _visible_ctas(context, REGISTER_LABEL, limit=180)
    candidates = [
        item for item in candidates
        if item["info"].get("tag") == "a"
        or "create" in _normalise(item["info"].get("text"))
        or "new user" in _normalise(item["info"].get("text"))
    ]
    selected = _select_apply_candidate(candidates)
    if selected is None:
        try:
            from gemini_navigation import build_candidates, choose_account_candidate
            # The LLM sees only visible link/button metadata, never field values.
            page_candidates = build_candidates(page)
            suggestion = choose_account_candidate(page, page_candidates)
            if suggestion:
                frame = page.frames[suggestion["frame_index"]]
                elements = frame.locator("a, button, [role='button'], [role='link'], [tabindex], [onclick]")
                element = elements.nth(suggestion["element_index"])
                # Re-check current label immediately before action; no model-provided selector is trusted.
                live_label = (element.get_attribute("aria-label") or
                              element.inner_text(timeout=500) or "").strip()
                from gemini_navigation import SAFE_CREATE, DENY
                if not DENY.search(live_label) and SAFE_CREATE.search(live_label):
                    selected = {"page": page, "element": element,
                                "info": {"text": live_label, "tag": "LLM-selected"}}
        except Exception as exc:
            print("Gemini-assisted registration selection not available:", type(exc).__name__)
    if selected is None:
        print("No unique Create Account/Register link was identified. Current page left unchanged.")
        return page
    target, element = selected["page"], selected["element"]
    before = set(context.pages)
    try:
        element.click(timeout=7000)
        try:
            target.wait_for_load_state("domcontentloaded", timeout=8000)
        except Exception:
            target.wait_for_timeout(1000)
    except Exception as exc:
        print("Registration navigation requires review:", type(exc).__name__)
        return target
    opened = [p for p in context.pages if p not in before]
    result = opened[-1] if opened else target
    print("Opened account-registration route:", result.url)
    return result
