"""Navigate from official job description to application registration without submitting."""
import re

APPLY_LABEL = re.compile(r"^\s*(apply now|apply for this job|apply for job|apply)\s*$", re.I)
SUBMISSION_LABEL = re.compile(r"submit|send application|complete application|register|create account|accept", re.I)

def advance_to_application(page, context):
    """Click exactly one visible Apply CTA; never click registration/submission controls."""
    candidates = []
    for target in context.pages:
        for selector in ("a", "button", "[role=button]"):
            loc = target.locator(selector)
            for i in range(min(loc.count(), 150)):
                element = loc.nth(i)
                try:
                    if not element.is_visible():
                        continue
                    label = (element.inner_text(timeout=500) or "").strip()
                    if APPLY_LABEL.fullmatch(label) and not SUBMISSION_LABEL.search(label):
                        candidates.append((target, element, label))
                except Exception:
                    continue
    if len(candidates) != 1:
        print(f"Found {len(candidates)} Apply buttons. Please choose the correct one manually.")
        return page
    target, button, label = candidates[0]
    before = set(context.pages)
    try:
        button.click(timeout=5000)
        target.wait_for_timeout(1200)
    except Exception as exc:
        print("Apply navigation requires manual action:", type(exc).__name__)
        return target
    opened = [p for p in context.pages if p not in before]
    next_page = opened[-1] if opened else target
    print("Clicked", label, "and opened:", next_page.url)
    print("Account registration, consent and final submission remain review-only.")
    return next_page


def advance_to_registration(page, context):
    """If the Apply flow lands on sign-in, click one clear create-account link."""
    try:
        if page.locator('input[type="password"]').count() >= 2:
            print("Registration form detected.")
            return page
    except Exception:
        pass
    matcher = re.compile(r"^\s*(register|register now|create account|create an account|new user\??)\s*$", re.I)
    candidates = []
    for target in context.pages:
        for selector in ("a", "button", "[role=button]"):
            loc = target.locator(selector)
            for i in range(min(loc.count(), 120)):
                el = loc.nth(i)
                try:
                    if not el.is_visible():
                        continue
                    label = (el.inner_text(timeout=500) or "").strip()
                    if matcher.fullmatch(label):
                        candidates.append((target, el, label))
                except Exception:
                    continue
    if len(candidates) != 1:
        print(f"Found {len(candidates)} clear registration links; choose Register/Create Account manually if needed.")
        return page
    target, element, label = candidates[0]
    before = set(context.pages)
    try:
        element.click(timeout=5000)
        target.wait_for_timeout(1000)
    except Exception as exc:
        print("Registration navigation requires manual review:", type(exc).__name__)
        return target
    opened = [p for p in context.pages if p not in before]
    result = opened[-1] if opened else target
    print("Opened registration route:", label, result.url)
    return result
