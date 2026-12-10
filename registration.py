"""Automate routine A*STAR registration fields with strict matching and consent gates."""
import secrets
import string

SERVICE = "international-job-agent"
DEFAULT_EMAIL = "simronbhuyan@u.nus.edu"
DEFAULT_FIRST = "Simron"
DEFAULT_LAST = "Bhuyan"
DEFAULT_RESIDENCE_COUNTRY = "Singapore"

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
    """Store generated credential in macOS Keychain via keyring, never project files."""
    try:
        import keyring
    except ImportError as exc:
        raise RuntimeError("Install keyring with: python -m pip install keyring") from exc
    keyring.set_password(SERVICE, username, password)

def _page_is_open(page):
    try:
        return page is not None and not page.is_closed()
    except Exception:
        return False

def _visible_frames(page):
    """Return attached frames while tolerating pages closing during inspection."""
    if not _page_is_open(page):
        return []
    try:
        frames = list(page.frames)
    except Exception:
        return []
    result = []
    for frame in frames:
        try:
            if not frame.is_detached():
                result.append(frame)
        except Exception:
            continue
    return result

def _field_metadata(frame):
    """Collect visible input metadata; a frame may disappear at any Playwright call."""
    found = []
    try:
        if frame.is_detached():
            return found
        loc = frame.locator("input, textarea")
        count = min(loc.count(), 120)
    except Exception:
        return found
    for index in range(count):
        try:
            if frame.is_detached():
                break
            element = loc.nth(index)
            if not element.is_visible():
                continue
            meta = element.evaluate("""el => {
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
            if not meta.get("disabled") and meta.get("type") not in (
                "hidden", "password", "checkbox", "radio", "file", "submit", "button"
            ):
                found.append({"element": element, "meta": meta, "frame": frame, "index": index})
        except Exception:
            # SAP can refresh a form/iframe between count(), nth(), and evaluate().
            continue
    return found

def _norm(meta):
    return " ".join(str(meta.get(key, "")) for key in (
        "name", "id", "placeholder", "aria", "autocomplete", "labels"
    )).lower()

def _score_field(item, kind):
    """Score one field's non-sensitive metadata against a known registration field."""
    meta = item["meta"]
    text = _norm(meta)
    if kind == "email":
        if any(term in text for term in ("confirm", "retype", "repeat", "verify")):
            return 0
        score = 0
        if "email" in text:
            score += 8
        if meta.get("type") == "email":
            score += 5
        if "username" in text:
            score += 2
        return score
    if kind == "email_confirm":
        score = 0
        if any(term in text for term in ("confirm", "retype", "repeat", "verify")):
            score += 8
        if "email" in text:
            score += 5
        return score
    if kind == "first":
        if any(term in text for term in ("first name", "firstname", "given name", "givenname")):
            return 12
        if "first" in text and "name" in text:
            return 10
        return 0
    if kind == "last":
        if any(term in text for term in ("last name", "lastname", "family name", "familyname", "surname")):
            return 12
        if "last" in text and "name" in text:
            return 10
        return 0
    return 0

def _unique_best(fields, kind):
    """Return a unique highest-scoring field; ties are deliberately not guessed."""
    scored = [(item, _score_field(item, kind)) for item in fields]
    scored = [(item, score) for item, score in scored if score > 0]
    if not scored:
        return None
    scored.sort(key=lambda pair: pair[1], reverse=True)
    if len(scored) > 1 and scored[0][1] == scored[1][1]:
        return None
    return scored[0][0]


def _residence_field_score(meta):
    """Only match residence fields; normalise camelCase and reject citizenship/birth fields."""
    import re
    raw = " ".join(str(meta.get(key, "")) for key in (
        "name", "id", "placeholder", "aria", "labels"
    ))
    # Split camelCase before lowercasing so countryOfBirth becomes "country of birth".
    raw = re.sub(r"([a-z0-9])([A-Z])", r"\\1 \\2", raw)
    text = re.sub(r"[_\\-]+", " ", raw).lower()
    text = re.sub(r"\\s+", " ", text).strip()
    if any(word in text for word in (
        "nationality", "citizenship", "passport", "country of birth",
        "place of birth", "birth country", "country born"
    )):
        return 0
    score = 0
    if "country" in text:
        score += 3
    if any(term in text for term in ("residence", "residing", "resident", "current location")):
        score += 8
    if "region" in text:
        score += 2
    # A bare country/countryRegion dropdown is not enough to infer residence.
    return score if score >= 8 else 0

def select_residence_country(page, country=DEFAULT_RESIDENCE_COUNTRY):
    """Select Singapore only in an unambiguous Country/Region of Residence control."""
    if not _page_is_open(page):
        print("Residence country not selected: registration page is closed.")
        return False
    candidates = []
    for frame in _visible_frames(page):
        try:
            selects = frame.locator("select")
            count = min(selects.count(), 80)
        except Exception:
            continue
        for index in range(count):
            try:
                element = selects.nth(index)
                if not element.is_visible():
                    continue
                meta = element.evaluate("""el => {
                    const labels = el.labels ? Array.from(el.labels).map(x => x.innerText || x.textContent || '') : [];
                    return {name:el.name||'', id:el.id||'', aria:el.getAttribute('aria-label')||'',
                            placeholder:el.getAttribute('placeholder')||'', labels:labels.join(' ')};
                }""")
                score = _residence_field_score(meta)
                if score >= 8:
                    candidates.append((score, element))
            except Exception:
                continue
    if not _page_is_open(page):
        print("Residence country not selected: registration page closed during inspection.")
        return False
    candidates.sort(key=lambda item: item[0], reverse=True)
    if not candidates or (len(candidates) > 1 and candidates[0][0] == candidates[1][0]):
        print(f"Country/Region of Residence not uniquely identified; please select {country} manually.")
        return False
    element = candidates[0][1]
    try:
        options = element.locator("option")
        matches = []
        for index in range(min(options.count(), 500)):
            option = options.nth(index)
            label = (option.inner_text(timeout=500) or "").strip()
            value = option.get_attribute("value") or ""
            if label.casefold() == country.casefold() or label.casefold().startswith(country.casefold() + " ("):
                matches.append((label, value))
        if len(matches) != 1:
            print(f"Residence dropdown did not contain one unambiguous {country} option; select it manually.")
            return False
        element.select_option(label=matches[0][0], timeout=5000)
        print(f"Selected Country/Region of Residence: {country}")
        return True
    except Exception as exc:
        print("Could not select residence country automatically:", type(exc).__name__)
        return False

def scan_registration_fields(page):
    """Print visible field metadata only; never print current values."""
    rows = []
    for frame_number, frame in enumerate(_visible_frames(page)):
        for item in _field_metadata(frame):
            meta = item["meta"]
            rows.append(item)
            print(
                f"frame={frame_number} input[{item['index']}] type={meta.get('type')} "
                f"name={meta.get('name','')[:70]} id={meta.get('id','')[:70]} "
                f"placeholder={meta.get('placeholder','')[:70]} aria={meta.get('aria','')[:70]} "
                f"label={meta.get('labels','')[:100]}"
            )
    return rows

def prepare_registration(page, username=DEFAULT_EMAIL, first=DEFAULT_FIRST, last=DEFAULT_LAST):
    """Fill high-confidence email/name/password fields and store password in Keychain."""
    frames = _visible_frames(page)
    if not frames:
        print("The registration page is no longer available. Reopen the A*STAR registration form and retry.")
        return False

    fields = []
    password_fields = []
    for frame in frames:
        fields.extend(_field_metadata(frame))
        try:
            if frame.is_detached() or not _page_is_open(page):
                continue
            passwords = frame.locator('input[type="password"]')
            password_count = min(passwords.count(), 10)
        except Exception:
            continue
        for index in range(password_count):
            try:
                element = passwords.nth(index)
                if element.is_visible():
                    password_fields.append(element)
            except Exception:
                continue

    if not _page_is_open(page):
        print("The registration page closed during inspection. Reopen it and retry; no values were submitted.")
        return False
    if len(password_fields) < 2:
        print("Expected two visible password fields but could not safely inspect them. Keep the registration page open and retry.")
        return False

    primary_email = _unique_best(fields, "email")
    confirm_email = _unique_best(fields, "email_confirm")
    if confirm_email is None and primary_email is not None:
        candidates = [item for item in fields if _score_field(item, "email") > 0]
        if len(candidates) == 2:
            confirm_email = next((item for item in candidates if item is not primary_email), None)

    select_residence_country(page, DEFAULT_RESIDENCE_COUNTRY)

    field_map = {
        "Email Address": (primary_email, username),
        "Retype Email Address": (confirm_email, username),
        "First Name": (_unique_best(fields, "first"), first),
        "Last Name": (_unique_best(fields, "last"), last),
    }
    filled = {}
    for label, (item, value) in field_map.items():
        try:
            if item is None or not _page_is_open(page):
                filled[label] = False
            else:
                item["element"].fill(value, timeout=5000)
                filled[label] = True
        except Exception:
            filled[label] = False

    if not _page_is_open(page):
        print("The registration tab closed while filling identity fields. No registration action taken.")
        return False

    password = generate_password()
    try:
        password_fields[0].fill(password, timeout=5000)
        password_fields[1].fill(password, timeout=5000)
        store_password(username, password)
    except Exception as exc:
        print("Password could not be filled/stored securely; no registration action taken:", type(exc).__name__)
        return False
    finally:
        del password

    for label, success in filled.items():
        print(("Filled: " if success else "Needs manual review: ") + label)
    if not all(filled.values()):
        print("Some fields were not confidently matched. Use Scan current page; no uncertain field was guessed.")
    print("Generated password stored in macOS Keychain under service:", SERVICE)
    print("Review the selected residence country; citizenship and residence are not interchangeable.")
    return True

def click_register_after_consent(page):
    """Click Register only after user's typed consent and a personally checked Terms box."""
    print("Review the website's Terms of Use and privacy notice in the browser.")
    consent = input("If you personally agree to the Terms of Use, type I AGREE: ").strip()
    if consent != "I AGREE":
        print("Consent not given; Register was not clicked.")
        return False
    checkbox_checked = False
    for frame in _visible_frames(page):
        try:
            labels = frame.locator("label")
            for index in range(min(labels.count(), 100)):
                label = labels.nth(index)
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
