"""Evidence-grounded candidate-to-vacancy matching.

Scores are technical relevance heuristics, not hiring probabilities. Eligibility is
screened separately by eligibility.assess and always requires human verification.
"""
import re
from eligibility import assess

CATEGORY_WEIGHT = {
    "Programming": 1.15,
    "AI / ML": 1.35,
    "Data / Backend": 1.3,
    "Frontend": 0.9,
    "Cloud / DevOps": 1.0,
    "Databases": 0.8,
}
ALIASES = {
    "javascript/typescript": ("javascript", "typescript"),
    "gitlab ci/cd": ("gitlab", "ci/cd"),
    "hugging face transformers": ("hugging face", "transformers"),
    "scikit-learn": ("scikit-learn", "scikit learn"),
}

def _contains(text, term):
    pattern = r"(?<![a-z0-9])" + re.escape(term.casefold()) + r"(?![a-z0-9])"
    return re.search(pattern, text.casefold()) is not None

def _profile_skills(profile):
    skills = []
    for fact in profile.get("facts", []):
        if fact.get("category") != "skills":
            continue
        category = fact.get("field", "")
        weight = CATEGORY_WEIGHT.get(category, 1.0)
        for raw in fact.get("value", "").split(","):
            term = re.sub(r"\s+", " ", raw).strip()
            if len(term) >= 2:
                skills.append((term, weight, category))
    # Keep deterministic order and remove duplicates case-insensitively.
    unique = {}
    for term, weight, category in skills:
        unique.setdefault(term.casefold(), (term, weight, category))
    return list(unique.values())

def validate_profile(profile):
    if not isinstance(profile, dict):
        raise ValueError("Candidate profile is missing or malformed. Run python agent.py build-profile.")
    if profile.get("application_ready") is not True:
        raise ValueError("Candidate profile has not passed its quality gate. Rebuild and review it before matching.")
    if not profile.get("facts"):
        raise ValueError("Candidate profile contains no evidence-backed facts.")
    if not _profile_skills(profile):
        raise ValueError("Candidate profile has no structured technical skills.")

def match_job(job, profile):
    """Return an explainable 0-100 technical fit and separate eligibility review."""
    validate_profile(profile)
    title = str(job.get("title", "") or "")
    description = str(job.get("description", "") or "")
    text = (title + " " + description).casefold()
    skills = _profile_skills(profile)
    total_weight = sum(weight for _, weight, _ in skills)
    matched = []
    title_matched = []
    matched_weight = 0.0
    for term, weight, category in skills:
        aliases = ALIASES.get(term.casefold(), (term,))
        found = next((alias for alias in aliases if _contains(text, alias)), None)
        if found:
            matched.append(term)
            matched_weight += weight
            if _contains(title, found):
                title_matched.append(term)
    coverage = matched_weight / total_weight if total_weight else 0.0
    title_bonus = min(12, len(title_matched) * 2)
    profile_text = " ".join(
        str(fact.get("field", "")) + " " + str(fact.get("value", ""))
        for fact in profile.get("facts", [])
    ).casefold()
    role_families = (
        "software engineer", "software development engineer", "backend",
        "platform", "machine learning", "research engineer", "data engineer",
        "data scientist",
    )
    role_matches = [
        family for family in role_families
        if _contains(title, family) and _contains(profile_text, family)
    ]
    role_bonus = min(16, len(role_matches) * 8)
    technical = min(100, round(coverage * 80 + title_bonus + role_bonus))
    screening = assess({"title": title, "description": description})
    missing = [term for term, _, _ in sorted(skills, key=lambda item: -item[1]) if term not in matched]
    reasons = list(screening["reasons"])
    if not description.strip():
        reasons.append("Full description missing: technical match is title-only and unreliable")
    if matched:
        reasons.insert(0, "Matched skills: " + ", ".join(matched[:10]))
    else:
        reasons.insert(0, "No candidate skill terms matched the title or stored description")
    return {
        "technical": technical,
        "eligibility_status": screening["status"],
        "eligible_to_auto_apply": False,
        "matched_skills": matched,
        "missing_skills": missing[:8],
        "title_matches": title_matched,
        "role_matches": role_matches,
        "reasons": (["Role alignment: " + ", ".join(role_matches)] if role_matches else []) + reasons,
        "description_available": bool(description.strip()),
    }

def rank_jobs(jobs, profile, market=None, minimum_score=0, limit=50):
    """Rank job mappings, keeping eligibility status independent from technical fit."""
    results = []
    for job in jobs:
        if market and str(job.get("market") or "").casefold() != market.casefold():
            continue
        result = match_job(job, profile)
        if result["technical"] < minimum_score:
            continue
        results.append((job, result))
    # Put reviewable jobs before blocked jobs at the same technical score.
    results.sort(key=lambda pair: (
        pair[1]["eligibility_status"] == "BLOCKED",
        -pair[1]["technical"],
        int(pair[0].get("id", 0) or 0),
    ))
    return results[:limit]
