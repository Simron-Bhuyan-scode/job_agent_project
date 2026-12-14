# International Job Application Agent (review-before-submission)

A **local runnable starter project**, based on the uploaded NUS/Dell resume and the existing 300-company spreadsheet. It contains a 300-row company seed list, five A*STAR job URL leads, an evidence-labelled profile, a SQLite tracker, keyword matching, tailored DOCX drafts and a guarded Playwright browser helper.

**No application has been submitted.** The original company tracker does not have verified careers links for most companies; the 300 rows are *research targets*, not 300 verified open jobs. The five seeded A*STAR URLs are leads whose availability and work-pass conditions require rechecking.

## Setup

Use Python 3.11 or newer on macOS, Windows PowerShell or Linux.

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
python -m pip install -r requirements.txt
python -m playwright install chromium
python agent.py init
python agent.py rank
python agent.py show 1
python agent.py tailor 1
python agent.py status 1 REVIEW
python agent.py browser 1
```

The browser helper opens the job URL in a new, isolated browser context. You log in manually. It can autofill **only** exact, uniquely labelled text fields defined in `data/form_answers.json` (copy the `.example.json` file and add only verified values). It **never clicks a submit button**. You must inspect all fields and submit manually, after approval. If you submit, record confirmation evidence:

```bash
python agent.py status 1 APPROVED
# Type APPROVE 1 when prompted; this only records your review approval.
# Submit manually in your browser and save employer confirmation.
python agent.py status 1 SUBMITTED --evidence 'Employer confirmation number or email subject/date'
# Type CONFIRM 1 when prompted.
python agent.py export
```

To add a real vacancy, manually inspect the **official** employer careers page, confirm it is open, and then:

```bash
python agent.py add --company 'Example Co' --market 'Singapore' --title 'ML Engineer Intern' --url 'https://example.com/careers/job/123' --description 'Python, PyTorch, internship May 2027' --eligibility 'Check Student Pass work exemption and employer policy'
python agent.py rank
```

## Workflow and safeguards

1. Research a target company from `data/companies.csv`. Verify the exact official job URL and description. Add only live, relevant jobs to SQLite.
2. `rank` calculates **rough keyword fit**, not a hiring probability. Review visa rules, graduate eligibility, job language, seniority, and deadlines manually.
3. `tailor ID` generates an **editable, evidence-based Word draft** in `outputs/`. The generated file contains conservative wording and flags unverified coursework/metrics. Review it, remove internal caveats before sending, and export a PDF yourself after review.
4. `status ID REVIEW` then `status ID APPROVED` records a human decision. No automatic submission occurs.
5. `browser ID` opens the vacancy and fills a small allowlist of exact label matches. It does **not** upload files, answer legal eligibility questions, bypass CAPTCHAs, or submit. Upload the reviewed resume manually.
6. After *you* submit, `status ID SUBMITTED --evidence '...'` records confirmation. `export` writes a portable CSV log.

## User profile and privacy

- Profile: Indian citizen; NUS Student's Pass; no Japanese yet; May 2027 internship availability; full-time work possible subject to NUS approval and proper immigration status.
- NUS: MSc AI for Science, Aug 2026-Dec 2027. Dell: SWE1/SWE2, Java/Spring Boot/Kafka/Python/Kubernetes and ML diagnostics. IEEE CNN/optimisation publication.
- Scientific datasets and AI-for-optics are **user-described coursework**; no invented methods, chips, or results.
- `data/source_resume.pdf` contains private contact information. Keep this folder private. Do not commit it, `data/profile.json`, `data/form_answers.json`, or the SQLite DB to a public repository.
- Browser sessions are ephemeral and are **not** saved. No credentials are stored by the app. Do not paste passwords into the agent or enable unattended authentication.

## Limitations and next development milestones

- Not a turnkey unattended crawler: many career portals prohibit scraping or automation and have different forms. The Playwright helper works only on visible, uniquely labelled inputs, not every ATS.
- No LLM API is configured; tailoring is rule/evidence-based, not generative. Adding a model requires an explicit provider, credentials, prompt-injection protection, and claim validation.
- No automatic job discovery, cloud hosting, email follow-up, CAPTCHA handling, automated visa determination, or employer submission. Add these as separately reviewed modules, subject to site rules.
- Current seeded openings have not been revalidated at runtime. Work authorisation must be assessed for each vacancy; a Student's Pass is not a general full-time work permit.

## Files

- `agent.py`: CLI, SQLite tracking, matching, resume drafting and guarded browser helper
- `data/companies.csv`: 300 original target rows
- `data/seed_jobs.csv`: five earlier A*STAR leads, unverified as currently open
- `data/profile.json`: source-labelled verified/user-reported profile
- `data/source_resume.pdf`: original resume (private)
- `data/form_answers.example.json`: limited autofill example
- `tests/test_agent.py`: core smoke tests
# job_agent_project

## LaTeX PDF resume generation

Install a LaTeX distribution containing `pdflatex`. On Ubuntu/Debian:

```bash
sudo apt update
sudo apt install texlive-latex-base texlive-latex-recommended texlive-fonts-recommended poppler-utils
python agent.py init
python agent.py tailor 1
```

The `tailor` command now writes `outputs/job_001_tailored_REVIEW.tex` and `outputs/job_001_tailored_REVIEW.pdf`. It requires `pdflatex`; a missing compiler raises an actionable error. Review the resume before uploading it. Text-based PDFs improve ATS parsing but do not guarantee any numerical ATS score. Job-specific matching against the complete vacancy description is a separate future feature.


## Original resume only (current behaviour)

The user-provided PDF is the single source for all applications. **Do not rewrite or regenerate it.** Copy the exact PDF into `data/master_resume.pdf` on your local computer (this path is gitignored). Run `python agent.py tailor 1` to associate the unchanged file with job 1 and log its SHA-256 hash; this does not create a new resume or upload it to an employer. The browser helper still does not automatically upload the file or submit applications. Earlier instructions about LaTeX-generated PDFs are superseded by this section. Match scores remain heuristic and do not establish a 70% ATS score.

## Public ATS job discovery (new)

The agent can now import **public job feeds** from Greenhouse and Lever, without logging in or submitting applications. You must provide a verified official board identifier for each company; the 300-company CSV is a research list, not a verified mapping of ATS boards.

```bash
python agent.py init
python agent.py discover --provider greenhouse --board COMPANY_BOARD_TOKEN --company "Company Name" --market Singapore
# OR
python agent.py discover --provider lever --board COMPANY_BOARD_TOKEN --company "Company Name" --market Japan
python agent.py rank
python agent.py show 6
```

Replace `COMPANY_BOARD_TOKEN` with the employer's actual Greenhouse/Lever board token after checking the employer's careers page. Discovery only imports titles containing engineering/AI/data/intern keywords and matching the chosen market's listed location. Unmatched remote and unlabelled locations are skipped, and imported jobs remain **unverified for visa, language, timing and experience eligibility**. Run the tests with:

```bash
python -m unittest discover -s tests -p "test_*.py"
```

Use `data/master_resume.pdf` unchanged; `python agent.py tailor ID` merely associates that file with the job. The browser helper does not submit applications.

## Eligibility screening (December 2026 update)

`python agent.py rank` now separates technical keyword relevance from eligibility screening. Senior/Staff/Principal/Manager/Director titles, explicit PhD requirements, Japanese proficiency requirements and experience requirements above the current 1–3-year target are flagged as `BLOCKED` in the ranking output. Those postings cannot be marked `APPROVED` through the CLI. Citizenship/sponsorship signals are warnings for manual verification, not legal conclusions. The existing database application status is not silently rewritten by `rank`. Jobs without a full description remain `REVIEW_NEEDED`, not confirmed eligible.

Use:

```bash
python -m unittest discover -s tests -p "test_*.py"
python agent.py rank
python agent.py show 20
```

An HTTP 404 for `--board COMPANY_BOARD_TOKEN` means the example placeholder was not replaced with a verified official ATS board ID. The discovery command now reports this without a full traceback.

The original PDF remains unchanged and application submission is still manual.

## Browser attachment (opt-in)

After reviewing a job, use:

```bash
python agent.py browser JOB_ID --attach-resume
```

This opens the official job URL, fills only exact labelled fields from the local answers file, and attaches `data/master_resume.pdf` **only when the current page has exactly one file-upload input**. Multiple upload controls, missing files and failed attachments require manual handling. Check the attachment and every answer before manually submitting. The command never clicks Submit and does not confirm an application was sent.

Mixed titles such as `Senior Research Engineer / Research Engineer` are now `REVIEW_NEEDED` rather than automatically blocked, but the employer's junior-track requirements must still be checked.

## Interactive registration and multi-step forms

Run:

```bash
python agent.py browser 1 --interactive
```

In Chromium, click **Apply Now** and navigate to the registration page manually. In the terminal choose **2** to fill the registration text fields and optionally type a password into a hidden local prompt. The password is not saved or printed. Choose **1** to inspect current-page field metadata; choose **3** after navigating to a resume-upload form to attach your original PDF if there is one unambiguous file input. Choose **4** to fill your saved routine answers. Select **5** to exit the interactive menu.

The assistant never clicks Register, accepts terms, opts you into marketing, bypasses verification, or submits applications. Select country of residence and review consent choices yourself. The screenshot-specific password constraints are checked only for the registration helper. This feature is not yet validated against the live A*STAR page and may require manual corrections if field labels differ.

## Apply Now navigation and Outlook (experimental)

Run `python agent.py browser 1 --interactive`. The browser attempts to click **one unambiguous visible Apply Now / Apply CTA** on the job-description page before presenting the interactive menu. It never clicks Register, Create Account, Accept, or Submit. If there are zero or multiple matching buttons, navigate manually.

The interactive menu has option **5 Open Outlook for verification**, which opens `https://outlook.office.com/mail/` in a separate browser tab. This does **not** read email automatically or follow verification links. You sign in to Outlook and review the verification message yourself. Full automatic verification requires a separately authorised Microsoft Graph OAuth connection, sender and link validation, and site-specific verification handling; none of that is implemented yet. No mailbox password is stored by the agent.

This branch has not been live-tested against the A*STAR registration system. Test with `python -m unittest discover -s tests -p "test_*.py"`.

## Automatic Outlook account-verification email lookup (Microsoft Graph)

The browser flow now has an optional local Outlook lookup. This is separate from ChatGPT's connected Outlook mailbox: the local Python app needs its own Microsoft Entra delegated OAuth registration.

1. Create a **public client / mobile & desktop** app registration in Microsoft Entra for your Microsoft 365 work/school tenant (or ask NUS IT if user app registration is restricted).
2. Add delegated Microsoft Graph permissions `Mail.Read` and `User.Read`; enable public-client/device-code flow. No client secret is required for a public client.
3. Set the app's Application (client) ID in your local shell: `export MSAL_CLIENT_ID="YOUR_CLIENT_ID"`.
4. Install updated dependencies: `python -m pip install -r requirements.txt`.
5. Copy `data/outlook_settings.example.json` to `data/outlook_settings.json`. Keep only sender domains and link domains confirmed from the employer's official careers site/email. The local file is gitignored.
6. Run `python agent.py browser JOB_ID --interactive`, finish the employer's registration step, then choose **6 Retrieve and open trusted verification link**. Complete Microsoft device-code login if prompted.

The helper checks messages received after the application browser flow started, addressed to the configured email, from allowlisted sender domains, and with exactly one HTTPS verification-like link on an allowlisted link domain. It opens only that unique matching link. It does not read unrelated messages, click arbitrary links, handle CAPTCHA/MFA challenges, submit applications, accept terms, or register accounts. If sender/link domains differ from the configured list, the helper stops and asks for manual review. Do not add a domain to the allowlist until you have independently verified it against official employer documentation.

NUS tenant policy may require administrator consent or block custom application registrations. The ChatGPT Outlook connection does not share its token with this local Python process. The local Graph integration has not been live-tested against the A*STAR ATS; verify locally with the automated unit tests and complete registration manually where the site requires a challenge.

## Automatic A*STAR account registration (experimental)

This update changes the Playwright browser profile to a persistent local profile at `.browser_profile/`, so the employer session and any Outlook Web sign-in can persist between runs on this Mac. This directory is gitignored and should remain local.

Install the new OS-keychain dependency after switching branches:

```bash
python -m pip install -r requirements.txt
```

Launch the application flow:

```bash
python agent.py browser JOB_ID --interactive
```

The agent attempts to click one unambiguous Apply/Apply Now control. In the interactive menu:
- Choose **2** to fill the A*STAR email/name fields, generate a compliant 16-character password, and store it in the macOS Keychain through Python `keyring`. The password is not printed or written to project files.
- Select **Country/Region of Residence** yourself. Residence is not inferred from citizenship.
- Sign in to Outlook Web once through menu option **5** if you want that browser profile to retain your Outlook session.
- Review the A*STAR Terms of Use and privacy notice. Tick the Terms checkbox yourself. Choose **8** and type `I AGREE` only if you actually consent; the program then clicks a unique Register button.
- Use menu option **3** on the application upload page to attach the unchanged `data/master_resume.pdf`.

The script does not accept terms or marketing preferences automatically, bypass MFA/CAPTCHA, or click the final job-application Submit button. Account creation is performed only after explicit typed consent and a detected checked Terms box. The password is stored in the OS keychain; the first keychain write may trigger a macOS permission prompt.

### Outlook integration boundary

ChatGPT's connected Outlook mailbox is not an authentication token that local Python can reuse. This app can open Outlook Web in its persistent Playwright profile; you may need to sign in once and complete MFA in that browser. Automatic Outlook Web message search and verification-link extraction are not yet validated against the live NUS Outlook UI or A*STAR sender. The separate Microsoft Graph module requires an Entra client ID and is not required for the interactive browser flow. Until browser-based email parsing is tested against the actual message, do not assume email verification is automatic.

This registration automation is an experimental form helper and has not been live-tested against the current A*STAR registration portal. Some form controls or CAPTCHA/verification steps may require manual completion.

### Current registration flow clarification

The browser now attempts both navigation steps automatically: (1) the unique Apply/Apply Now CTA from the vacancy page, and (2) one unique Register/Create Account link if the destination is a sign-in page. If a registration form with two password inputs is already open, it will not click another Register control. Ambiguous routes are left for review.

The interactive registration menu is now:
1. Scan current page.
2. Autofill email/name and generate/store a password in macOS Keychain.
3. Attach the unchanged original PDF.
4. Fill saved routine answers.
5. Open Outlook Web in the persistent browser profile.
6. Optional Graph verification (requires separate Entra setup; not needed when using ChatGPT's connected Outlook).
7. Exit.
8. Click Register only after the user has ticked the Terms checkbox and types `I AGREE`.

The country/region of residence is deliberately left for the user to choose; country of citizenship is not a safe substitute. Marketing preferences remain untouched.

## Apply CTA detection fix

The Apply-navigation helper now queries anchors, buttons and role-buttons with one combined selector (so the same DOM control is not counted once per selector), normalises labels, deduplicates copies that point to the same destination, and scores the primary "Apply Now" CTA above generic Apply controls. If distinct destinations remain equally plausible, it refuses to guess and prints their labels/URLs. This needs a fresh live test on A*STAR.

The `.browser_profile/` directory preserves the local Chromium session and is gitignored. The generated registration password is held in macOS Keychain using `keyring`. The agent must not tick Terms/marketing boxes itself; it can click Register only after the user has independently ticked Terms and types `I AGREE` in the terminal.

## Optional Gemini-assisted navigation

The browser uses deterministic Playwright selectors first. If it cannot identify a unique Create Account link after Apply Now opens the sign-in route, it can optionally ask Gemini to choose from a bounded list of visible interactive controls. It sends only each visible control's label, role and URL origin/path; it does not send form values, passwords, resume contents, mailbox content, or the full page text. The model can only recommend a candidate index. Local code rechecks the live label against a strict allowlist (`Create account`, `Register`, `Sign up`, `New user`) before clicking. It cannot choose Submit, Apply, Accept, Terms or login controls. If there is no clear choice, the browser pauses rather than guessing.

To enable:

1. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Set it in your local terminal: `export GEMINI_API_KEY="YOUR_KEY"` (do not commit it or paste it into chat).
3. Install updated dependencies: `python -m pip install -r requirements.txt`.
4. Run: `python agent.py browser JOB_ID --interactive`.

Default model: `gemini-3.8-flash`; override with `export GEMINI_MODEL="MODEL_ID"` if Google changes availability. Google currently lists a free tier for Gemini API models including Gemini 3.8 Flash, with limits; requests in the free tier may be used to improve Google products. Do not send personal details or sensitive page content. This integration deliberately sends only minimal button metadata. See Google's [current pricing and free-tier terms](https://ai.google.dev/gemini-api/docs/pricing) and [Computer Use guidance](https://ai.google.dev/gemini-api/docs/generate-content/computer-use). This is an LLM-assisted DOM choice, not a general visual computer-use agent.

### Gemini 503 handling and `.env` loading

The agent loads `GEMINI_API_KEY` and `GEMINI_MODEL` from the project-root `.env` automatically through `python-dotenv`; `.env` is gitignored. After a `503 UNAVAILABLE` capacity response, account navigation retries the primary model once with a short backoff and then tries `gemini-3.5-flash-lite`. It does not retry or switch models for authentication, invalid-request, or quota (`429`) errors. `gemini-3.5-flash-lite` is listed by Google's current model lifecycle documentation; model and free-tier availability remain project/region/quota dependent.

Example `.env`:

```dotenv
GEMINI_API_KEY=your_new_key_here
GEMINI_MODEL=gemini-3.8-flash
```

## Gemini capacity fallback and secret hygiene

The local navigator retries a primary Gemini model once after a 503 capacity/overload response, then falls back to the documented `gemini-3.1-flash-lite` model. It does not retry 401/403 authentication failures or 429 quota errors as capacity errors. The fallback code and tests are on `feature/automatic-account-registration`.

The `.env` and `data/outlook_settings.json` files were removed from this branch because local secrets and personal configuration must not be committed. Recreate `.env` locally after pulling; `.env` is gitignored. Use a newly generated Gemini API key: any key previously committed or pasted into a support conversation must be revoked. Do not restore the old value.

## Playwright closed-tab recovery and Apply diagnostics

The browser-navigation helper now filters out closed tabs, identifies the currently live tab after Apply Now, checks for popups/new tabs, and prints a short list of open tab URLs. The interactive menu refreshes its active page before each command, so a stale Page reference no longer causes repeated `TargetClosedError` messages during scans. If an ATS flow closes every page, the agent reports that and stops rather than acting on a stale element. Tests cover recovery to the last live tab.

Gemini fallback logs now distinguish a provider capacity failure from a model response that returned no unambiguous account-creation choice. It also recognises an HTTP 503 exposed as an exception status attribute.

### A*STAR SAP registration page reached

A live run confirmed that Apply Now opens SAP SuccessFactors host `career44.sapsf.com` with `login_ns=register`, and the helper detected two password inputs (registration form detected). In interactive mode, option **2** fills email/name fields where exact labels are found, generates a password matching the displayed rules, and stores it in macOS Keychain. Review all populated values, choose Country/Region of Residence manually, and check consent/marketing options yourself. The menu now explicitly shows option **8**; use it only after reviewing and agreeing to Terms and personally ticking the Terms checkbox. It clicks a unique Register button only after the terminal confirmation `I AGREE`.

### SAP SuccessFactors registration field matching

The A*STAR registration page was reached successfully. The previous live attempt detected the two password fields, generated a password and stored it in macOS Keychain, but did not match email/name fields because the helper previously required exact accessible labels on the top-level page. The revised helper inspects visible inputs across attached frames and matches only high-confidence semantic metadata (associated label, placeholder, aria-label, name, id and autocomplete). Ties and unclear fields are left untouched. The Scan menu now reports this metadata without reading input values. The menu explicitly displays option 8 for Register after the user has reviewed Terms, checked the Terms checkbox, and typed `I AGREE`.

### Chromium profile already in use

The agent detects Playwright's `Opening in existing browser session` / profile-in-use error and prints a focused recovery message. The persistent `.browser_profile/` directory holds the saved employer/Outlook browser session; do not delete it or its lock files. Close any existing **Google Chrome for Testing** window/process created by the job agent, then rerun the command. If a previous run crashed, inspect/quit only the leftover Playwright Chromium process; do not terminate the user's ordinary Chrome browser unless they intend to close it.

### SAP page closes during field inspection

The registration field scanner now catches Playwright page/frame teardown between `locator.count()`, element lookup and metadata inspection. Detached or closed frames are skipped. If the top-level registration tab closes, autofill stops with an actionable message and does not proceed to password storage or registration. Reopen the A*STAR registration form and rerun option 2. The added tests cover a frame closing during count, a closed page, and a safe stop.

### Singapore residence autofill

The registration helper now defaults the A*STAR **Country/Region of Residence** field to `Singapore`, based on the user's stated current residence. It only selects Singapore when a unique visible native `<select>` has metadata matching a residence-country/region field and the dropdown has one exact Singapore option. It excludes labels/IDs containing nationality, citizenship, passport country, or country of birth. If SAP uses a custom or ambiguous control, it leaves it unchanged and reports that the user must select Singapore manually. The value is included in tests.

### Account creation and legal consent

The agent can fill the registration form and select residence automatically. It must not agree to A*STAR's Terms of Use or privacy notice for the user. After the user reads the terms and personally checks the Terms checkbox, option `8` plus typed `I AGREE` lets the agent click the unique Register button. It does not accept marketing preferences. Local Outlook verification is not currently automatic without an approved local Microsoft Graph app registration; the ChatGPT Outlook connection cannot be passed into local Playwright. Option `5` opens Outlook Web in the same persistent browser profile for the user to sign in; Graph mode requires `MSAL_CLIENT_ID` and the permitted delegated permissions.

## A*STAR application form preparation (option 9)

After logging in and reaching the A*STAR application form, use interactive menu option **9 Prepare A*STAR job application**. This helper prepares the form from the selected original resume facts and the user's stated coursework:

- Fills exact uniquely identified fields for email, first/last name, preferred name, residence country (Singapore), citizenship (India), +65 contact code when its dropdown uniquely identifies Singapore/+65, and the Research Area text.
- Fills the existing first NUS qualification row where exact labels are present: National University of Singapore, MSc in Artificial Intelligence for Science, country of study Singapore, Aug 2026–Dec 2027. It does not invent day-of-month values; date controls that only accept full dates remain for review.
- Prints the second qualification (IIIT Bhubaneswar BTech Computer Engineering, Dec 2020–Jun 2024) and four Dell Technologies experience rows, with exact resume month/year dates and concise source-based summaries, for the repeating sections.
- Reads `APPLICANT_PHONE` from local `.env` (or `Primary Contact Number` from ignored `data/form_answers.json`) to fill the phone number. Add `APPLICANT_PHONE=+6581616635` to your local ignored `.env` if you want the resume-listed number prefilled.
- Leaves Full Name as per NRIC/Passport/FIN for exact ID matching; qualification level/branch/course type/honours dropdowns for your review; prior A*STAR employment question unanswered; and the legal declaration untouched.
- Does not click Save, Apply, Submit, or any declaration/consent control. Review and save the form yourself.

The helper uses exact field labels so `Country` is not confused with `Country of Study`. Ambiguous controls are skipped. It is experimental against A*STAR SAP SuccessFactors: run tests locally and inspect the populated form before relying on any value.

Tests: `python -m unittest discover -s tests -p "test_*.py"`.

### SAP portal landing vs. job application form

If the browser remains on the SAP `portalcareer` landing route, option 9 now stops before changing fields. The user must complete Sign In/Create Account in the open browser and navigate to the actual job application form first. This prevents the helper from reporting every field as missing on a login/portal page. Gemini 503 capacity errors are provider availability issues; a configured API key can be present while the model service is unavailable. No key rotation is needed for a 503. After the full form with contact, qualification and application sections is displayed, run option 9 again.

## Free local LLM (Ollama + Qwen 3.5 4B)

The project now supports local inference using Ollama at `http://127.0.0.1:11434` and defaults to `qwen3.5:4b`. No Gemini API key is required for these commands. On the user's Apple M5 / 16 GB Mac, install Ollama, then run `ollama pull qwen3.5:4b` and keep the Ollama app/service running.

Install updated Python dependencies:

```bash
python -m pip install -r requirements.txt
```

Check the local model:

```bash
python agent.py test-local-llm
```

Build an evidence-grounded candidate profile from the unchanged local PDF:

```bash
python agent.py build-profile
python agent.py show-profile
```

The profile is written to `data/candidate_profile.json`, which is gitignored. The extractor asks the model to quote source evidence verbatim and only retains facts whose evidence string is an exact substring of extracted PDF text. The source PDF is never modified or uploaded to any model provider; the prompt is sent only to the local Ollama service. The Ollama client requests JSON schema output and disables visible thinking to avoid the long self-dialogue observed in the interactive CLI.

This is the first local-LLM integration stage: resume extraction and profile persistence are implemented. It does not yet autonomously complete ATS forms, decide legal/work-authorisation questions, or submit applications. Coursework details described in chat (ramen spectra, butterfly wings, metals, AI for Optics) should be stored as user-reported context separately from resume-derived facts, with that distinction preserved. Review the generated profile before using it for job matching or form filling.

Environment overrides: `OLLAMA_HOST` (default `http://127.0.0.1:11434`), `OLLAMA_MODEL` (default `qwen3.5:4b`), and `OLLAMA_TIMEOUT` (default 180 seconds).

### Local Qwen resume extraction timeout fix

The first `build-profile` attempt timed out at the original 180-second request limit while sending the entire PDF in one prompt. Resume extraction now splits text into paragraph-aware chunks (3,500 characters maximum), asks for at most 12 concise facts per chunk, and retains only facts whose evidence is an exact substring of that chunk. The default Ollama timeout is now 600 seconds (override with `OLLAMA_TIMEOUT`) and JSON generation is capped at 1,200 tokens. A timeout is reported separately from a connection failure. Run `python agent.py test-local-llm`, then `python agent.py build-profile`; progress is printed per chunk. The first extraction may still take several minutes while Qwen loads. Do not rerun the model through `ollama run` concurrently with profile building; use one Ollama request at a time.

### Qwen response parsing

The first chunked extraction attempt reached Ollama but Qwen returned commentary/fenced text around its JSON, which failed strict `json.loads`. The client now accepts clean JSON, Markdown-fenced JSON, or a valid JSON object/array embedded in short surrounding commentary. It still rejects responses with no valid JSON object and does not save unverified facts. Added parser tests. The user reported 60/60 tests passing before this parser update; rerun the suite after pulling. If Qwen still returns no JSON, check the Ollama version and model compatibility, then try `ollama run qwen3.5:4b` with a prompt that explicitly requests only JSON.

## Comprehensive resume facts (deterministic + local Qwen)

Candidate profile building now combines two sources from the exact local master PDF: (1) deterministic extraction of labelled sections (contact, both education entries, Dell role headings and their following bullet blocks, publication/scientific AI, technical projects, skills, awards), and (2) Qwen facts from local Ollama. Every retained fact must include evidence that is an exact substring of extracted PDF text. This prevents the LLM from silently inventing content and recovers structured sections that it may omit.

Important source-version note: the current `data/master_resume.pdf` content described in the user's latest profile corresponds to three Dell roles: Software Engineer 2 (Apr 2025–Jul 2026), Software Engineer 1 (Aug 2024–Mar 2025), and Software Development Engineer Intern (Jan 2024–May 2024). Do not add a fourth role from another resume version unless the user explicitly changes the master PDF. The same source includes NUS MSc AI for Science (Aug 2026–Dec 2027 expected), IIIT Bhubaneswar BTech Computer Engineering (Dec 2020–Jun 2024), IEEE CCIS 2024 weed-identification publication, ProBuddy and SciLab projects, skills and awards. Rebuild after pulling with `python agent.py build-profile`, then inspect using `python agent.py show-profile`.

### Candidate profile quality gate

Profile extraction now parses the two-page original `Simron_Bhuyan_resume (4)(5).pdf` layout into separate education, employment, publication, project, skill, award and leadership facts. The source contains **four** Dell roles: Software Engineer 2 (Apr 2025–Jul 2026, Bangalore); Software Engineer 1 (Aug 2024–Mar 2025, Hyderabad); Software Development Engineer Intern (Jan 2024–May 2024, Hyderabad); Undergraduate Intern (May 2023–Jul 2023, Hyderabad). It contains two degrees (NUS MSc and IIIT Bhubaneswar BTech), one IEEE CCIS publication, three projects (ProBuddy, SciLab, Detecto), three listed awards and a leadership entry. Each deterministic record is retained only when its evidence is an exact substring of PDF-extracted text.

Qwen's oversized merged facts (value >600 chars or evidence >1200 chars) are discarded so whole project/award sections are not stored as a single fact. The generated profile records category counts, quality warnings and `application_ready`; it is only marked ready when minimum expected counts are present and no Qwen chunks failed. Rebuild after pulling with `python agent.py build-profile`, then inspect using `python agent.py show-profile`. This quality gate does not itself submit applications or determine work authorisation.

### Publication/project/award parser correction

PDF text extraction sometimes places decorative headings (for example `Live Demo`) on the same line as project titles or inserts spaces into headings. The parser now locates the full publication and project title strings in the raw extracted PDF text and bounds records by the next known title / awards heading. Awards are matched individually. Qwen is prevented from adding duplicate or merged facts in categories already owned by deterministic parsing (contact, education, employment, publication, projects, skills, awards, leadership and identity). This keeps project facts separate and avoids LLM duplicates overriding the source parser. Added tests asserting exactly one publication, three separately bounded projects, and three individual awards. The prior profile output had four Dell roles and two degrees, but was not application-ready because publication/award counts were low and the Qwen project facts merged whole sections. Pull the latest commits, rerun tests, rebuild `candidate_profile.json`, and inspect counts/warnings before use.

### Latest profile extraction fixes

The user's latest profile output reported 40 facts and still had no publication fact and only 2 awards, while Qwen was introducing malformed duplicate fields. Added whitespace-insensitive text matching for the IEEE publication title and the three award labels, because PDF text extraction may insert/remove whitespace around words. Qwen is now restricted to supplementary categories only (`coursework`, `achievement`, `certification`, `language`, `interest`, `research_detail`); contact, identity, education, employment, publication, projects, skills, awards and leadership remain deterministic-only. Regression tests simulate PDF whitespace artefacts and assert 1 publication, 3 awards and 4 separate Dell roles. Pull latest, run tests, rebuild profile, then confirm `Application-ready profile: True`; do not use the previous 40-fact profile for applications.

## Multi-company public discovery and profile-aware matching

The discovery layer supports **public Greenhouse and Lever job-board JSON feeds**. It does not guess ATS board IDs from company names and does not scrape login-only portals. The 300-company list remains a research target list; it is not a verified board directory.

1. Copy the example registry locally:

```bash
cp data/ats_boards.example.csv data/ats_boards.csv
```

2. For each company, verify its official careers site and public Greenhouse/Lever board identifier. Add only verified entries:

```csv
company,market,provider,board,enabled
Example Company,Singapore,greenhouse,verified-board-token,true
```

3. Run discovery across all enabled boards:

```bash
python agent.py discover-batch --limit-per-board 100
```

The registry is gitignored because it is a locally maintained research configuration. The batch importer validates provider and board-token syntax, skips disabled or incomplete rows, de-duplicates job URLs, and retains the existing location/title filters. It imports only public feed listings. It does not establish that a vacancy is still open or that the applicant is eligible.

### Match saved vacancies against the verified profile

After building the candidate profile and confirming `Application-ready profile: True`, run:

```bash
python agent.py match --market Singapore --min-score 20 --limit 50
# Or rank all configured markets:
python agent.py match --limit 100
```

The matcher reads only the local `data/candidate_profile.json` and refuses to run unless the profile passed its quality gate. It scores evidence-backed skills against each stored job's title and description, prints matched and missing skill terms, and keeps eligibility screening separate. Scores are transparent technical-overlap heuristics, not hiring probabilities or ATS scores. `BLOCKED` roles remain visible but should not be prioritised. Unknown work authorisation, graduation timing, sponsorship, and vacancy status remain manual checks.

No job is auto-approved, no legal eligibility is inferred, no employer account is accessed, and no application is submitted by discovery or matching. Use `show JOB_ID` to inspect a vacancy, and continue through the existing human-review workflow before any application.

## Singapore employer directory and Workday discovery

The Singapore priority research directory is `data/target_employer_research.csv`. It records the first-party career URL, observed career portal, ATS confidence, available connector and verification notes for ten employers. Entries marked "not confirmed" are research leads only; do not infer a vendor or board ID from a company name.

The batch ATS registry template now includes two Workday boards whose tenant, shard and site path were confirmed from the employers' first-party job URLs:

- Micron: `https://micron.wd1.myworkdayjobs.com/External`
- NVIDIA: `https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite`

Copy the updated template locally (it includes these two enabled Workday boards):

```bash
cp data/ats_boards.example.csv data/ats_boards.csv
python agent.py discover-batch --limit-per-board 100
```

The Workday adapter now uses the employer-published sitemap (`/External/siteMap.xml` for Micron and `/NVIDIAExternalCareerSite/siteMap.xml` for NVIDIA), checks `robots.txt` for the sitemap and each job page, stays on the exact same host and career-site path, and extracts only pages with Schema.org `JobPosting` data. It fetches pages sequentially with a delay. It does not call Workday's undocumented CXS endpoint, authenticate, bypass a 403/429/bot challenge, or automate applications. If a sitemap or page is disallowed or inaccessible, it is skipped; no restriction is bypassed.

At present Greenhouse, Lever and Workday are supported. Grab, Shopee, Sea, NCS, ST Engineering, Airwallex, Dell and AI Singapore are in the employer research CSV, but their discovered career portals are not yet wired to a supported feed. In particular, do not assume the Airwallex secondary Ashby references establish its custom career site's API, and do not assume the Dell Oracle Candidate Experience URL exposes a permitted public API. Those need separate verification/adapters.

After importing:

```bash
python agent.py match --market Singapore --min-score 20 --limit 100
```

The matcher still requires the local candidate profile to pass its quality gate. Workday listings are leads, not confirmed eligibility; assess the full role, student work authorisation, graduation timing, sponsorship and opening status manually.

## Dell Oracle Candidate Experience discovery

Dell's first-party career portal uses a public Oracle Candidate Experience-style path:
`https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/jobs`.
The project now has a conservative `oracle_ce` provider for Dell's public search page. It:
- accepts only Dell's exact first-party HTTPS host and careers search path;
- checks the host's robots.txt before reading the search page and each job detail;
- follows only same-host links under `/hcmUI/CandidateExperience/en/sites/careers/job/`;
- extracts only job pages containing Schema.org `JobPosting` JSON-LD;
- does not call undocumented Oracle REST endpoints or authenticate; if static HTML exposes no job links, it stops with a diagnostic instead of guessing an API.

The example ATS registry includes one Dell Singapore search page alongside Micron and NVIDIA. Dell's current public search index has shown Singapore engineering roles including Software Engineer 2 and Software Principal Engineer (AI), but posting status and suitability must be rechecked on the live employer page.

To add the Dell row to an existing local config without replacing Micron/NVIDIA, append it once:

```bash
printf '%s\n' 'Dell Technologies,Singapore,oracle_ce,https://enterpriseplatform.dell.com/hcmUI/CandidateExperience/en/sites/careers/jobs?lastSelectedFacet=LOCATIONS&selectedLocationsFacet=300000000471332&mode=location,true' >> data/ats_boards.csv
```

Then run `python agent.py discover-batch --limit-per-board 100`. If robots.txt blocks the search or detail page, or the public page does not expose structured job links, discovery stops; use Dell's official search manually. This adapter has offline tests only until a local run confirms that Dell's public HTML is accessible under its robots policy.
