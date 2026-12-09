"""Automate routine A*STAR account-registration fields with explicit consent gates."""
import getpass
import secrets
import string
from pathlib import Path

SERVICE = "international-job-agent"
DEFAULT_EMAIL = "simronbhuyan@u.nus.edu"
DEFAULT_FIRST = "Simron"
DEFAULT_LAST = "Bhuyan"

def generate_password(length=16):
    if not 8 <= length <= 18:
        raise ValueError("Password length must be 8–18 characters.")
    groups = [
        string.ascii_uppercase,
        string.ascii_lowercase,
        string.digits,
        "!@#$%&*?-_",
    ]
    chars = [secrets.choice(group) for group in groups]
    alphabet = "".join(groups)
    chars.extend(secrets.choice(alphabet) for _ in range(length - len(chars)))
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)

def store_password(username, password):
    """Store generated credential in OS keychain; never write it to project files."""
    try:
        import keyring
    except ImportError as exc:
        raise RuntimeError("Install keyring with: python -m pip install keyring") from exc
    keyring.set_password(SERVICE, username, password)

def _find_field(page, label):
    """Find one visible, exactly labelled field; avoid fuzzy duplicate matches."""
    try:
        loc = page.get_by_label(label, exact=True)
        if loc.count() == 1 and loc.first.is_visible():
            return loc.first
    except Exception:
        pass
    escaped = label.replace('"', '\\"')
    for selector in (f'input[aria-label="{escaped}"]', f'input[placeholder="{escaped}"]'):
        try:
            loc = page.locator(selector)
            if loc.count() == 1 and loc.first.is_visible():
                return loc.first
        except Exception:
            continue
    return None

def _fill(page, labels, value, input_type=None):
    for label in labels:
        loc = _find_field(page, label)
        if loc is None:
            continue
        if input_type:
            actual = (loc.get_attribute("type") or "").lower()
            if actual != input_type:
                continue
        loc.fill(value, timeout=5000)
        return True
    return False

def _select_country(page, country):
    labels = ["Country/Region of Residence", "Country / Region of Residence", "Country"]
    for label in labels:
        try:
            select = page.get_by_label(label, exact=False)
            if select.count() == 1 and select.first.is_visible():
                select.first.select_option(label=country, timeout=5000)
                return True
        except Exception:
            pass
    return False

def prepare_registration(page, username=DEFAULT_EMAIL, first=DEFAULT_FIRST, last=DEFAULT_LAST):
    """Fill email/name/password; ask the user for residence; keep password in OS keychain."""
    if not page.locator("input[type=password]").count():
        print("No password fields detected. Navigate to the A*STAR registration form first.")
        return False
    pwd_fields = page.locator('input[type="password"]')
    if pwd_fields.count() < 2:
        print("Expected password and retype-password fields; stopping for manual review.")
        return False
    password = generate_password()
    filled = {
        "Email Address": _fill(page, ["Email Address", "Email"], username),
        "Retype Email Address": _fill(page, ["Retype Email Address", "Confirm Email Address"], username),
        "First Name": _fill(page, ["First Name", "Given Name"], first),
        "Last Name": _fill(page, ["Last Name", "Surname", "Family Name"], last),
    }
    try:
        pwd_fields.nth(0).fill(password, timeout=5000)
        pwd_fields.nth(1).fill(password, timeout=5000)
        store_password(username, password)
    except Exception as exc:
        print("Password could not be stored securely. No registration action taken:", type(exc).__name__)
        return False
    finally:
        del password
    for label, ok in filled.items():
        print(("Filled: " if ok else "Needs manual review: ") + label)
    print("Generated password stored in your operating-system keychain under service:", SERVICE)
    print("Choose Country/Region of Residence manually; citizenship and residence are not interchangeable.")
    return True

def click_register_after_consent(page):
    """User confirms legal terms in terminal; then click a unique Register button."""
    print("Review the website's Terms of Use and privacy notice in the browser.")
    consent = input("If you personally agree to the Terms of Use, type I AGREE: ").strip()
    if consent != "I AGREE":
        print("Consent not given; Register was not clicked.")
        return False
    # Do not toggle checkboxes on the user's behalf; the user must tick the terms box.
    checkbox_checked = False
    for frame in page.frames:
        try:
            labels = frame.locator("label")
            for i in range(min(labels.count(), 80)):
                text = (labels.nth(i).inner_text(timeout=500) or "").lower()
                if "terms of use" in text or ("terms" in text and "agree" in text):
                    label = labels.nth(i)
                    control = label.locator('input[type="checkbox"]')
                    if control.count() == 1 and control.is_checked():
                        checkbox_checked = True
                    else:
                        target_id = label.get_attribute("for")
                        if target_id:
                            linked = frame.locator("#" + target_id)
                            if linked.count() == 1 and linked.get_attribute("type") == "checkbox" and linked.is_checked():
                                checkbox_checked = True
        except Exception:
            continue
    if not checkbox_checked:
        print("Please tick the Terms of Use checkbox yourself after reviewing it. Register not clicked.")
        return False
    buttons = page.get_by_role("button", name="Register", exact=True)
    if buttons.count() != 1 or not buttons.first.is_visible():
        print("Could not identify one unique Register button; no click performed.")
        return False
    buttons.first.click(timeout=5000)
    print("Register clicked after your explicit agreement. Check the page response.")
    return True
