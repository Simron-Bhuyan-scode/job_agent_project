"""Generate ATS-readable LaTeX PDF resumes from evidence-backed facts."""
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent

def escape(value):
    replacements = {
        "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
        "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
    }
    return "".join(replacements.get(char, char) for char in str(value))

def bullets(items):
    return "\\begin{itemize}\n" + "".join("\\item " + escape(x) + "\n" for x in items) + "\\end{itemize}\n"

def make(job_id, job, output_dir=None):
    out = Path(output_dir or ROOT / "outputs")
    out.mkdir(parents=True, exist_ok=True)
    stem = "job_%03d_tailored_REVIEW" % job_id
    title = (job["title"] or "").lower()
    research = any(k in title for k in ("research", "scientific", "ml", "ai", "sensing", "fusion"))
    dell = [
        "Developed an ML-powered production log analysis system identifying anomalies and automating root-cause detection; original resume reports an 80% reduction in incident diagnosis time.",
        "Developed a React and Spring Boot dashboard for real-time visibility and vendor API to database synchronisation.",
        "Led an Events Platform migration from Pivotal Cloud Foundry to Kubernetes, including integration and deployment automation.",
        "Built automated Snyk remediation across 20+ microservices, reducing manual security remediation effort by over 80%.",
        "Migrated API secrets to HashiCorp Vault and served as the team's Security Champion."
    ]
    if not research:
        dell = [dell[2], dell[1], dell[3], dell[0], dell[4]]
    projects = [
        "IEEE CCIS 2024: Weed Identification using Deep Learning and Meta-Heuristic Algorithms; CNN optimisation with GA, PSO and Grey Wolf Optimizer; 96.57% reported classification accuracy.",
        "ProBuddy: built a multi-agent assistant using Python, FastAPI, LangChain, ChromaDB and Angular, including RAG retrieval.",
        "NUS coursework: studied scientific datasets including Raman spectra, butterfly-wing data and materials, with attention to data-acquisition context.",
        "AI for Optics coursework: studied inverse design of photonic structures for quantum-computing applications."
    ]
    if not research:
        projects = [projects[1], projects[0], projects[2], projects[3]]
    tex = r"""\documentclass[10pt,a4paper]{article}
\usepackage[margin=0.68in]{geometry}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern}
\usepackage[hidelinks]{hyperref}
\usepackage{enumitem}
\usepackage{titlesec}
\setlist[itemize]{leftmargin=1.2em,nosep,topsep=2pt}
\titleformat{\section}{\bfseries\large}{}{0pt}{}[\titlerule]
\titlespacing*{\section}{0pt}{7pt}{3pt}
\pagestyle{empty}
\begin{document}
\begin{center}
{\LARGE\bfseries Simron Bhuyan}\\
simronbhuyan@u.nus.edu \quad +65 81616635 \quad linkedin.com/in/simronbhuyan
\end{center}
\section*{SUMMARY}
""" + escape("NUS MSc AI for Science student with approximately two years of Dell Technologies software engineering experience and published deep learning research.") + "\n" + r"\section*{EDUCATION}" + "\n" + escape("National University of Singapore — MSc Artificial Intelligence for Science, Aug 2026–Dec 2027 (expected)") + r"\\" + "\n" + escape("IIIT Bhubaneswar — BTech Computer Engineering, Dec 2020–Jun 2024; top 10 in cohort") + "\n" + r"\section*{EXPERIENCE}" + "\n" + r"\textbf{Dell Technologies — Software Engineer 2} \hfill Apr 2025–Jul 2026" + "\n" + bullets(dell) + r"\textbf{Dell Technologies — Software Engineer 1} \hfill Aug 2024–Mar 2025" + "\n" + bullets([
        "Built event-driven Java and Spring Boot microservices with Kafka for vendor-to-database synchronisation.",
        "Developed Python REST APIs and a React dashboard for deliverability analytics.",
        "Improved backend API performance and configured Splunk monitoring and alerts."
    ]) + r"\section*{RESEARCH AND PROJECTS}" + "\n" + bullets(projects) + r"\section*{TECHNICAL SKILLS}" + "\n" + escape("Python, Java, SQL, Spring Boot, FastAPI, Kafka, Redis, React, Kubernetes, Docker, PyTorch, scikit-learn, TensorFlow, LangChain, GitLab CI/CD, Splunk") + "\n" + r"\end{document}" + "\n"
    tex_path = out / (stem + ".tex")
    tex_path.write_text(tex, encoding="utf-8")
    compiler = shutil.which("pdflatex")
    if not compiler:
        raise RuntimeError("pdflatex is not installed. The editable .tex file was saved at " + str(tex_path))
    result = subprocess.run([compiler, "-interaction=nonstopmode", "-halt-on-error", "-output-directory", str(out), str(tex_path)], cwd=ROOT, capture_output=True, text=True, timeout=90)
    pdf = out / (stem + ".pdf")
    if result.returncode or not pdf.exists():
        raise RuntimeError("LaTeX compilation failed. Inspect " + str(out / (stem + ".log")))
    return pdf, tex_path
