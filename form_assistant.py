"""Interactive, review-only application form assistant."""
import getpass
import json
import os
from datetime import datetime, timezone
from pathlib import Path

def safe_fill(page, label, value):
    if not value:
        return False
    loc = page.get_by_label(label, exact=True)
    if loc.count() != 1 or not loc.first.is_visible():
        return False
    tag = loc.first.evaluate("(el) => el.tagName.toLowerCase()")
    kind = loc.first.get_attribute("type") or ""
    if tag not in ("input", "textarea") or kind.lower() in ("checkbox", "radio", "file", "submit", "button", "hidden"):
        return False
    loc.fill(value, timeout=3000)
    return True

def scan(page):
    """Print visible form field metadata without values, credentials or page text."""
    try:
        if page is None or page.is_closed():
            print("Selected browser tab is closed. Choose another open tab and retry.")
            return
    except Exception:
        print("Selected browser tab is no longer available.")
        return
    for frame in page.frames:
        try:
            fields = frame.locator("input, select, textarea")
            for i in range(min(fields.count(), 60)):
                field = fields.nth(i)
                if not field.is_visible():
                    continue
                tag = field.evaluate("(el) => el.tagName.toLowerCase()")
                typ = field.get_attribute("type") or tag
                name = field.get_attribute("name") or ""
                identifier = field.get_attribute("id") or ""
                print(f"  {tag} type={typ} name={name[:60]} id={identifier[:60]}")
        except Exception as exc:
            print("  Frame not accessible:", type(exc).__name__)

def fill_registration(page, email, first, last):
    """Fill registration fields, never check marketing or consent controls."""
    fields = {
        "Email Address": email,
        "Retype Email Address": email,
        "First Name": first,
        "Last Name": last,
    }
    for label, value in fields.items():
        try:
            print(("Filled" if safe_fill(page, label, value) else "Manual review required"), label)
        except Exception as exc:
            print("Manual review required", label, type(exc).__name__)
    # Password is read from local terminal; not stored or printed.
    choice = input("Fill password fields from a hidden terminal prompt? [y/N]: ").strip().lower()
    if choice == "y":
        secret = getpass.getpass("Account password (not saved): ")
        try:
            if not (8 <= len(secret) <= 18 and secret.isascii()
                    and not any(c.isspace() for c in secret)
                    and any(c.isupper() for c in secret)
                    and any(c.islower() for c in secret)
                    and any(not c.isalpha() for c in secret)):
                print("Password does not meet the displayed A*STAR constraints. Fill manually.")
            else:
                for label in ("Choose Password", "Retype Password"):
                    print(("Filled" if safe_fill(page, label, secret) else "Manual review required"), label)
        finally:
            del secret
    print("Country of residence, marketing preferences and Terms of Use must be reviewed and set manually.")

def attach_resume(page, resume_path):
    try:
        if page is None or page.is_closed():
            print("Selected browser tab is closed; resume was not attached.")
            return
    except Exception:
        print("Selected browser tab is unavailable; resume was not attached.")
        return
    path = Path(resume_path)
    if not path.is_file() or path.read_bytes()[:5] != b"%PDF-":
        print("Original PDF not found or invalid; attachment skipped.")
        return
    inputs = []
    for frame in page.frames:
        try:
            loc = frame.locator('input[type="file"]')
            for i in range(loc.count()):
                inputs.append(loc.nth(i))
        except Exception:
            continue
    if len(inputs) != 1:
        print(f"Found {len(inputs)} upload controls. Select the resume field manually.")
        return
    try:
        inputs[0].set_input_files(str(path))
        print("Attached original unchanged PDF. Verify the filename before submission.")
    except Exception as exc:
        print("Attachment requires manual action:", type(exc).__name__)

def interactive(page, root, started_at=None):
    """User navigates, logs in, and selects when to scan/fill current page."""
    answers_path = root / "data" / "form_answers.json"
    answers = json.loads(answers_path.read_text()) if answers_path.exists() else {}
    started_at = started_at or datetime.now(timezone.utc)
    outlook_settings_path = root / "data" / "outlook_settings.json"
    outlook_settings = json.loads(outlook_settings_path.read_text()) if outlook_settings_path.exists() else {}
    browser_context = page.context if page is not None else None
    while True:
        # Recover from an ATS popup/redirect closing the previous tab.
        if browser_context is not None:
            try:
                open_tabs = [tab for tab in browser_context.pages if not tab.is_closed()]
                if page is None or page.is_closed():
                    page = open_tabs[-1] if open_tabs else None
                    if page is not None:
                        print("Switched to live browser tab:", page.url)
                elif open_tabs and open_tabs[-1] is not page:
                    page = open_tabs[-1]
                    print("Current browser tab:", page.url)
            except Exception:
                page = None
        print("\n1 Scan current page | 2 Autofill registration + generate/save password | 3 Attach original PDF | 4 Fill saved routine answers | 5 Open Outlook tab | 6 Retrieve verification link (Graph setup) | 7 Exit | 8 Register after you accept Terms")
        choice = input("Choice: ").strip()
        if choice == "1":
            scan(page)
        elif choice == "2":
            if page is None:
                print("No live browser tab is available.")
                continue
            from registration import prepare_registration
            email = answers.get("Email Address", "simronbhuyan@u.nus.edu")
            first = answers.get("First Name", "Simron")
            last = answers.get("Last Name", "Bhuyan")
            ok = prepare_registration(page, email, first, last)
            if ok:
                print("Registration fields prepared. Review every field and choose Country/Region of Residence yourself.")
                print("After reviewing the Terms, tick the Terms checkbox yourself. Option 8 is available only after you agree.")
        elif choice == "3":
            attach_resume(page, root / "data" / "master_resume.pdf")
        elif choice == "4":
            for label, value in answers.items():
                if "password" in label.lower() or not isinstance(value, str):
                    continue
                try:
                    print(("Filled" if safe_fill(page, label, value) else "Skipped"), label)
                except Exception as exc:
                    print("Skipped", label, type(exc).__name__)
        elif choice == "5":
            mailbox = page.context.new_page()
            mailbox.goto("https://outlook.office.com/mail/", wait_until="domcontentloaded", timeout=45000)
            print("Outlook opened in another tab. Sign in and inspect the verification email manually.")
            print("Do not open unrelated links. Return to the application tab to finish verification.")
        elif choice == "6":
            try:
                from outlook_verification import wait_for_verification
                client_id = os.environ.get("MSAL_CLIENT_ID", "")
                sender_domains = outlook_settings.get("trusted_sender_domains", [])
                link_domains = outlook_settings.get("trusted_link_domains", [])
                recipient = outlook_settings.get("email", answers.get("Email Address", "simronbhuyan@u.nus.edu"))
                if not sender_domains or not link_domains:
                    print("Configure data/outlook_settings.json with employer sender/link domains verified from its official careers site.")
                    continue
                print("Microsoft sign-in may show a device code. Complete it only at Microsoft's official sign-in page.")
                result = wait_for_verification(client_id, recipient, started_at, sender_domains, link_domains)
                if not result:
                    print("No unique trusted verification email found. Check Outlook manually; no link was opened.")
                    continue
                print("Matched verification email:", result["subject"], "from", result["sender"])
                print("Opening verified link from allowlisted domain:", result["url"])
                page.goto(result["url"], wait_until="domcontentloaded", timeout=45000)
                print("Verification link opened. Complete any remaining challenge manually.")
            except Exception as exc:
                print("Outlook verification step unavailable:", type(exc).__name__, str(exc))
        elif choice == "7":
            break
        elif choice == "8":
            from registration import click_register_after_consent
            if page is None:
                print("No live browser tab is available.")
                continue
            click_register_after_consent(page)
        else:
            print("Choose 1–8. Register is clicked only after your typed consent and a checked Terms of Use box.")
