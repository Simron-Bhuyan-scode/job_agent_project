"""Conservative eligibility screening, separate from technical keyword fit."""
import html
import re

EXPERIENCE_YEARS = 2
TECH_TERMS = {
    "machine learning": 12, "research engineer": 12, "software engineer": 12,
    "backend": 12, "java": 8, "spring": 8, "kafka": 10,
    "kubernetes": 9, "python": 9, "deep learning": 9,
    "scientific": 9, "data scientist": 8, "intern": 5,
    "computer vision": 8, "pytorch": 8, "microservices": 8,
    "distributed systems": 8, "anomaly detection": 8,
}
SENIOR_TITLES = re.compile(r"\b(senior|staff|principal|lead|director|manager|head of|vp|vice president)\b", re.I)
PHD_TITLES = re.compile(r"\b(phd|doctoral|doctorate)\b", re.I)
PHD_REQUIREMENT = re.compile(
    r"(?:currently enrolled in|enrolled in|pursuing|must have|require(?:s|d)?|hold|have)\s+(?:an?\s+)?(?:ph\.?d\.?|doctoral|doctorate)\b",
    re.I,
)
YEARS_REQUIREMENT = re.compile(r"\b(\d{1,2})\s*\+?\s*(?:years|yrs)\s+(?:of\s+)?(?:relevant\s+|professional\s+|industry\s+|work\s+)?experience\b", re.I)
JAPANESE_REQUIRED = re.compile(r"\b(?:fluent|business.level|native|professional)\s+japanese\b|\bjapanese\s+(?:fluency|required|mandatory)\b|\bjlpt\s+n[1-3]\b", re.I)
CITIZEN_ONLY = re.compile(r"\b(?:us|u\.s\.|singapore|local)\s+citizens?\s+(?:only|required)\b|\b(?:citizenship|required\s+citizenship)\b|\bpermanent\s+residents?\s+only\b", re.I)
NO_SPONSORSHIP = re.compile(r"\b(?:no|cannot|unable to|do not)\s+(?:provide|offer|support)?\s*(?:visa\s+)?sponsorship\b|\bwithout\s+(?:visa\s+)?sponsorship\b", re.I)

def clean(text):
    text = re.sub(r"<[^>]*>", " ", text or "")
    return re.sub(r"\s+", " ", html.unescape(text)).strip()

def assess(job):
    title = str(job["title"] or "")
    description = clean(str(job["description"] or ""))
    full = title + " " + description
    lower = full.lower()
    technical = min(100, 10 + sum(weight for term, weight in TECH_TERMS.items() if term in lower))
    blockers = []
    warnings = []
    mixed_seniority = bool(re.search(r"\\bsenior\\s+research\\s+engineer\\s*/\\s*research\\s+engineer\\b", title, re.I))
    if SENIOR_TITLES.search(title) and not mixed_seniority:
        blockers.append("Senior/management-level title")
    if mixed_seniority:
        warnings.append("Mixed senior/non-senior title: confirm the junior track and its requirements")
    if PHD_TITLES.search(title):
        blockers.append("PhD-level role title")
    if PHD_REQUIREMENT.search(description):
        blockers.append("PhD/doctoral qualification stated as a requirement")
    requirements = [int(n) for n in YEARS_REQUIREMENT.findall(description)]
    if requirements and max(requirements) > EXPERIENCE_YEARS + 1:
        blockers.append(f"Requires {max(requirements)}+ years; profile targets 1–3 years")
    if JAPANESE_REQUIRED.search(full):
        blockers.append("Japanese-language proficiency required")
    if CITIZEN_ONLY.search(full):
        warnings.append("Potential citizenship or residency restriction: verify exact wording")
    if NO_SPONSORSHIP.search(full):
        warnings.append("Potential visa-sponsorship restriction: verify exact wording")
    if not description:
        warnings.append("No full job description stored; cannot assess requirements")
    if not blockers:
        warnings.append("Work authorisation, graduation and start dates still require confirmation")
    return {
        "technical": technical,
        "status": "BLOCKED" if blockers else "REVIEW_NEEDED",
        "reasons": blockers + warnings,
        "eligible_to_auto_apply": False,
    }
