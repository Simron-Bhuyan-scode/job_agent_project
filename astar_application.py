"""A*STAR application form preparation using verified resume/coursework facts.

Fills only uniquely matched visible fields. Never clicks Apply/Submit, certifies
declarations, selects answers to employer eligibility questions, or invents dates.
"""
import json
import os
import re
from pathlib import Path

EMAIL = "simronbhuyan@u.nus.edu"
FIRST_NAME = "Simron"
LAST_NAME = "Bhuyan"
PREFERRED_NAME = "Simron"
RESIDENCE = "Singapore"
CITIZENSHIP = "India"
PHONE_COUNTRY_CODE = "+65"

# Exact resume month/year dates. Do not invent a day for date-only controls.
QUALIFICATIONS = [
    {
        "institution": "National University of Singapore",
        "country": "Singapore",
        "course": "MSc in Artificial Intelligence for Science",
        "start": "Aug 2026",
        "end": "Dec 2027",
    },
    {
        "institution": "International Institute of Information Technology, Bhubaneswar",
        "country": "India",
        "course": "Bachelor of Technology in Computer Engineering",
        "start": "Dec 2020",
        "end": "Jun 2024",
    },
]

DELL_EXPERIENCE = [
    {
        "title": "Undergraduate Intern",
        "company": "Dell Technologies",
        "location": "Hyderabad, India",
        "start": "May 2023",
        "end": "Jul 2023",
        "summary": "Optimised the PCF Monitor platform and developed the Organisations & Spaces Monitoring Module; automated operational data extraction using shell scripting.",
    },
    {
        "title": "Software Development Engineer Intern",
        "company": "Dell Technologies",
        "location": "Hyderabad, India",
        "start": "Jan 2024",
        "end": "May 2024",
        "summary": "Developed the Developer Portal What's New feature and a Markdown editor with live preview; collaborated through Agile development, code reviews and production deployment workflows.",
    },
    {
        "title": "Software Engineer 1",
        "company": "Dell Technologies",
        "location": "Hyderabad, India",
        "start": "Aug 2024",
        "end": "Mar 2025",
        "summary": "Developed event-driven Spring Boot microservices using Kafka, a Python REST API and React deliverability reporting platform, and optimised backend APIs and database interactions.",
    },
    {
        "title": "Software Engineer 2",
        "company": "Dell Technologies",
        "location": "Bangalore, India",
        "start": "Apr 2025",
        "end": "Jul 2026",
        "summary": "Developed ML-powered production log analysis and a Resync Dashboard; led Events Platform migration from PCF to Kubernetes; built Snyk remediation automation across 20+ microservices and supported application security improvements.",
    },
]

RESEARCH_AREA = (
    "MSc AI for Science coursework includes machine-learning applications to different "
    "scientific datasets, including ramen spectra, butterfly-wing data and metals data. "
    "The coursework examines the scientific context of each dataset and how the data "
    "were obtained or extracted. AI for Optics coursework covered inverse-design concepts "
    "for optical structures and quantum-computing chip design using light. These are "
    "coursework topics studied, not claims of completed chip designs."
)

def _open(page):
    try:
        return page is not None and not page.is_closed()
    except Exception:
        return False

def _frames(page):
    if not _open(page):
        return []
    try:
        return [frame for frame in page.frames if not frame.is_detached()]
    except Exception:
        return []

def _norm(value):
    return re.sub(r"\s+", " ", (value or "").replace("*", " ")).strip().casefold()

def _field_metadata(element):
    return element.evaluate("""el => {
      const labels = el.labels ? Array.from(el.labels).map(x => (x.innerText || x.textContent || '').trim()) : [];
      const wrap = el.closest('label');
      if (wrap) labels.push((wrap.innerText || wrap.textContent || '').trim());
      return {
        labels,
        aria: (el.getAttribute('aria-label') || '').trim(),
        placeholder: (el.getAttribute('placeholder') || '').trim(),
        name: (el.name || '').trim(),
        id: (el.id || '').trim()
      };
    }""")

def _matches_label(meta, label_variants):
    wanted = {_norm(x) for x in label_variants}
    components = [meta.get("aria", ""), meta.get("placeholder", ""),
                  meta.get("name", ""), meta.get("id", "")]
    components.extend(meta.get("labels", []))
    return any(_norm(component) in wanted for component in components if component)

def _find_unique(page, label_variants, tags=("input", "textarea", "select")):
    matches = []
    for frame in _frames(page):
        for tag in tags:
            try:
                locator = frame.locator(tag)
                count = min(locator.count(), 250)
            except Exception:
                continue
            for i in range(count):
                try:
                    element = locator.nth(i)
                    if not element.is_visible():
                        continue
                    meta = _field_metadata(element)
                    # Exact label/aria/placeholder match takes precedence. Name/id only
                    # work as exact normalized metadata matches to avoid Country matching
                    # Country of Study or other similarly named controls.
                    if _matches_label(meta, label_variants):
                        matches.append(element)
                except Exception:
                    continue
    return matches[0] if len(matches) == 1 else None

def _fill_text(page, labels, value, results):
    if not value:
        results.append((labels[0], "skipped: no verified value"))
        return False
    element = _find_unique(page, labels, ("input", "textarea"))
    if element is None:
        results.append((labels[0], "manual review: field not uniquely identified"))
        return False
    try:
        kind = (element.get_attribute("type") or "").casefold()
        if kind in ("checkbox", "radio", "file", "submit", "button", "hidden", "password"):
            results.append((labels[0], "skipped: unsafe input type"))
            return False
        element.fill(value, timeout=4000)
        results.append((labels[0], "filled"))
        return True
    except Exception as exc:
        results.append((labels[0], "manual review: " + type(exc).__name__))
        return False

def _select_exact(page, labels, option_labels, results):
    element = _find_unique(page, labels, ("select",))
    if element is None:
        results.append((labels[0], "manual review: dropdown not uniquely identified"))
        return False
    try:
        option_locator = element.locator("option")
        options = []
        for i in range(min(option_locator.count(), 500)):
            option = option_locator.nth(i)
            text = (option.inner_text(timeout=500) or "").strip()
            value = option.get_attribute("value") or ""
            options.append((text, value))
        wanted = {x.casefold() for x in option_labels}
        hits = [(text, value) for text, value in options if text.casefold() in wanted]
        if len(hits) != 1:
            results.append((labels[0], "manual review: no unique exact option"))
            return False
        element.select_option(value=hits[0][1], timeout=4000)
        results.append((labels[0], "selected " + hits[0][0]))
        return True
    except Exception as exc:
        results.append((labels[0], "manual review: " + type(exc).__name__))
        return False


def _application_form_ready(page):
    """Require several application-specific fields; a SAP portal/login landing is not enough."""
    if not _open(page):
        return False
    try:
        path = page.url.split("?", 1)[0].lower()
    except Exception:
        path = ""
    if "/portalcareer" in path:
        return False
    probes = [
        ("Email Address",),
        ("First Name (Given Name)", "First Name"),
        ("Last Name (Family Name/Surname)", "Last Name"),
        ("Citizenship",),
        ("Institution Attended",),
    ]
    hits = sum(
        1 for labels in probes
        if _find_unique(page, labels, ("input", "textarea", "select")) is not None
    )
    return hits >= 3

def prepare_application(page, root, answers=None):
    """Prepare only safe, uniquely identifiable A*STAR application fields."""
    if not _open(page):
        print("A*STAR application tab is closed. Reopen the application form and retry.")
        return False
    try:
        current_url = page.url.split("?", 1)[0]
    except Exception:
        current_url = "(URL unavailable)"
    if not _application_form_ready(page):
        print("This is not yet the A*STAR job application form.")
        print("Current page:", current_url)
        print("The current run reached the SAP portal landing page, but Gemini navigation was unavailable (503 capacity errors).")
        print("In the open browser, complete Sign In or Create Account and navigate to the application form.")
        print("Then choose option 9 again. No fields were changed.")
        return False
    answers = answers or {}
    results = []

    # Basic contact and profile fields. Phone comes from local, ignored answers/.env only.
    phone = answers.get("Primary Contact Number") or os.getenv("APPLICANT_PHONE", "")
    for labels, value in [
        (("Email Address",), EMAIL),
        (("First Name (Given Name)", "First Name"), FIRST_NAME),
        (("Last Name (Family Name/Surname)", "Last Name"), LAST_NAME),
        (("Preferred Name",), PREFERRED_NAME),
        (("Primary Contact Number",), phone),
        (("Research Area", "Research Area (Only applicable to applicants for research positions)"), RESEARCH_AREA),
    ]:
        _fill_text(page, labels, value, results)

    _select_exact(page, ("Country",), ("Singapore",), results)
    _select_exact(page, ("Citizenship",), ("India",), results)
    _select_exact(page, ("Country of Study",), ("Singapore",), results)

    # Select +65 only if a uniquely identified country/region-code dropdown contains
    # one exact Singapore/+65 option; otherwise leave for review.
    code_element = _find_unique(page, ("Primary Contact Country/Region Code",), ("select",))
    if code_element is not None:
        try:
            opts = code_element.locator("option")
            hits = []
            for i in range(min(opts.count(), 300)):
                item = opts.nth(i)
                label = (item.inner_text(timeout=500) or "").strip()
                value = item.get_attribute("value") or ""
                if "+65" in label and "singapore" in label.casefold():
                    hits.append((label, value))
            if len(hits) == 1:
                code_element.select_option(value=hits[0][1], timeout=4000)
                results.append(("Primary Contact Country/Region Code", "selected " + hits[0][0]))
            else:
                results.append(("Primary Contact Country/Region Code", "manual review: +65 option not unique"))
        except Exception as exc:
            results.append(("Primary Contact Country/Region Code", "manual review: " + type(exc).__name__))
    else:
        results.append(("Primary Contact Country/Region Code", "manual review: dropdown not uniquely identified"))

    # Qualification row 1 is the existing NUS row in the supplied form. Fill only
    # unique fields that already exist; do not guess dropdown classifications/date days.
    nus = QUALIFICATIONS[0]
    for labels, value in [
        (("Institution Attended",), nus["institution"]),
        (("Course of Study",), nus["course"]),
        (("Start Date",), nus["start"]),
        (("End Date",), nus["end"]),
    ]:
        _fill_text(page, labels, value, results)

    # Legal-name-as-ID, qualification classifications, A*STAR employment history,
    # work-history repeat rows and the final declaration require direct confirmation.
    for label, reason in [
        ("Full Name as per NRIC/Passport/FIN", "enter exactly as printed on your ID"),
        ("Qualification Level / Branch of Study / Course Type / Class of Honours", "choose the exact official dropdown values"),
        ("Additional qualification row (IIIT Bhubaneswar)", "add a second Qualifications row and fill the BTech dates/course"),
        ("Work Experience (4 Dell roles)", "add four Work Experience rows using the resume dates and titles"),
        ("Have you ever worked with A*STAR?", "answer truthfully; not inferable from the resume"),
        ("Application declaration", "read and personally certify; agent will not tick or submit"),
    ]:
        results.append((label, "manual review: " + reason))

    print("\nA*STAR application preparation:")
    for label, status in results:
        print(f"  {label}: {status}")
    if not phone:
        print("Set APPLICANT_PHONE in your local .env (or add Primary Contact Number to ignored data/form_answers.json) to autofill the phone number.")
    print("\nVerified qualification details to enter in the repeatable Qualifications section:")
    for item in QUALIFICATIONS:
        print(f"  {item['institution']} | {item['course']} | {item['country']} | {item['start']} to {item['end']}")
    print("\nVerified Dell work-history rows to add in the repeatable Work Experience section:")
    for item in DELL_EXPERIENCE:
        print(f"  {item['title']} | {item['company']} | {item['location']} | {item['start']} to {item['end']}")
        print("    " + item["summary"])
    print("\nMonth/year dates are copied from the résumé; do not invent day-level dates.")
    print("No legal declaration was accepted and no application was submitted.")
    return True

def resume_rows():
    """Return local resume facts for user review; do not submit or transform the master PDF."""
    return {"qualifications": QUALIFICATIONS, "work_experience": DELL_EXPERIENCE}
