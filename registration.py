"""Automate routine A*STAR registration fields with strict field matching and consent gates."""
import secrets
import string

SERVICE = "international-job-agent"
DEFAULT_EMAIL = "simronbhuyan@u.nus.edu"
DEFAULT_FIRST = "Simron"
DEFAULT_LAST = "Bhuyan"

def generate_password(length=16):
    if not 8 <= length <= 18:
        raise ValueError("Password length must be 8–18 characters.")
    groups = [string.ascii_uppercase, string.ascii_lowercase, string.digits, "!@#$%&*?-_"]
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

def _visible_frames(page):
    try:
        return [frame for frame in page.frames if not frame.is_detached()]
    except Exception:
        return []

def _field_metadata(frame):
    """Return visible field handles and non-sensitive metadata; never read field values."""
    found = []
    loc = frame.locator("input, textarea")
    for index in range(min(loc.count(), 120)):
        el = loc.nth(index)
        try:
            if not el.is_visible():
                continue
            meta = el.evaluate("""el => {
                const labels = el.labels ? Array.from(el.labels).map(x => x.innerText || x.textContent || '') : [];
                const parentLabel = el.closest('label');
                if (parentLabel) labels.push(parentLabel.innerText || parentLabel.textContent || '');
                return {
                    type: (el.getAttribute('type') || '').toLowerCase(),
                    name: el.getAttribute('name') || '',
                    id: el.getAttribute('id') || '',
                    placeholder: el.getAttribute('placeholder') || '',
                    aria: el.getAttribute('aria-label') || '',
                    autocomplete: el.getAttribute('autocomplete') || '',
                    labels: labels.join(' '),
                    disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true'
                };
            }""")
            if not meta.get("disabled") and meta.get("type") not in ("hidden", "password", "checkbox", "radio", "file", "submit", "button"):
                found.append({"element": el, "meta": meta, "frame": frame, "index": index})
        except Exception:
            continue
    return found

def _norm(meta):
    return " ".join(str(meta.get(k, "")) for k in
                    ("name", "id", "placeholder", "aria", "autocomplete", "labels")).lower()

def _score_field(item, kind):
    meta = item["meta"]
    text = _norm(meta)
    if kind == "email":
        if any(x in text for x in ("confirm", "retype", "repeat", "verify")):
            return 0
        score = 0
        if "email" in text: score += 8
        if meta.get("type") == "email": score += 5
        if "username" in text: score += 2
        return score
    if kind == "email_confirm":
        score = 0
        if any(x in text for x in ("confirm", "retype", "repeat", "verify")): score += 8
        if "email" in text: score += 5
        return score
    if kind == "first":
        if any(x in text for x in ("first name", "firstname", "given name", "givenname")): return 12
        if "first" in text and "name" in text: return 10
        return 0
    if kind == "last":
        if any(x in text for x in ("last name", "lastname", "family name", "familyname", "surname")): return 12
        if "last" in text and "name" in text: return 10
        return 0
    return 0

def _unique_best(fields, kind):
    scored = [(item, _score_field(item, kind)) for item in fields]
    scored = [(item, score) for item, score in scored if score > 0]
    if not scored:
        return None
    scored.sort(key=lambda x: x[1], reverse=True)
    if len(scored) > 1 and scored[0][1] == scored[1][1]:
        return None
    return scored[0][0]

def _fill_item(item, value):
    item["element"].fill(value, timeout=5000)
    return True

def scan_registration_fields(page):
    """Print visible field metadata, never values, so mappings can be refined safely."""
    items = []
    for frame_number, frame in enumerate(_visible_frames(page)):
        for item in _field_metadata(frame):
            m = item["meta"]
            items.append(item)
            print(
                f"frame={frame_number} input[{item['index']}] type={m.get('type')} "
                f"name={m.get('name')[:70]} id={m.get('id')[:70]} "
                f"placeholder={m.get('placeholder')[:70]} aria={m.get('aria')[:70]} "
                f"label={m.get('labels')[:100]}"
            )
    return items

def prepare_registration(page, username=DEFAULT_EMAIL, first=DEFAULT_FIRST, last=DEFAULT_LAST):
    """Fill high-confidence email/name/password fields and store password in OS keychain."""
    frames = _visible_frames(page)
    password_fields = []
    all_fields = []
    for frame in frames:
        loc = frame.locator('input[type="password"]')
        for i in range(loc.count()):
            el = loc.nth(i)
            try:
                if el.is_visible():
                    password_fields.append(el)
            except Exception:
                continue
        all_fields.extend(_field_metadata(frame))
    if len(password_fields) < 2:
        print("Expected visible password and retype-password fields; stopping for manual review.")
        return False

    primary_email = _unique_best(all_fields, "email")
    confirm_email = _unique_best(all_fields, "email_confirm")
    # If SAP gives two clear email-labelled inputs but omits Confirm/Retype identifiers,
    # use DOM order only when exactly two email candidates exist.
    if confirm_email is None:
        email_candidates = [item for item in all_fields if _score_field(item, "email") > 0]
        if primary_email is not None and len(email_candidates) == 2:
            confirm_email = next((x for x in email_candidates if x is not primary_email), None)

    field_map = {
        "Email Address": (primary_email, username),
        "Retype Email Address": (confirm_email, username),
        "First Name": (_unique_best(all_fields, "first"), first),
        "Last Name": (_unique_best(all_fields, "last"), last),
    }
    filled = {}
    for label, (item, value) in field_map.items():
        if item is None:
            filled[label] = False
            continue
        try:
            _fill_item(item, value)
            filled[label] = True
        except Exception:
            filled[label] = False

    password = generate_password()
    try:
        password_fields[0].fill(password, timeout=5000)
        password_fields[1].fill(password, timeout=5000)
        store_password(username, password)
    except Exception as exc:
        print("Password could not be filled/stored securely. No registration action taken:", type(exc).__name__)
        return False
    finally:
        del password

    for label, ok in filled.items():
        print(("Filled: " if ok else "Needs manual review: ") + label)
    if not all(filled.values()):
        print("Unmatched fields are not guessed. Run menu option 1 to inspect field names/labels.")
    print("Generated password stored in macOS Keychain under service:", SERVICE)
    print("Choose Country/Region of Residence manually; citizenship and residence are not interchangeable.")
    return True

def click_register_after_consent(page):
    """User confirms legal terms in terminal; then click a unique Register button."""
    print("Review the website's Terms of Use and privacy notice in the browser.")
    consent = input("If you personally agree to the Terms of Use, type I AGREE: ").strip()
    if consent != "I AGREE":
        print("Consent not given; Register was not clicked.")
        return False
    checkbox_checked = False
    for frame in _visible_frames(page):
        try:
            labels = frame.locator("label")
            for i in range(min(labels.count(), 100)):
                label = labels.nth(i)
                text = (label.inner_text(timeout=500) or "").lower()
                if "terms of use" in text or ("terms" in text and "agree" in text):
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
    buttons = []
    for frame in _visible_frames(page):
        loc = frame.get_by_role("button", name="Register", exact=True)
        if loc.count() == 1 and loc.first.is_visible():
            buttons.append(loc.first)
    if len(buttons) != 1:
        print("Could not identify one unique Register button; no click performed.")
        return False
    buttons[0].click(timeout=5000)
    print("Register clicked after your explicit agreement. Check the page response.")
    return True
