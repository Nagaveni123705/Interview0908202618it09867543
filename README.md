# Interview Success Hub

Easiest: double-click RUN_WINDOWS.bat (Mac/Linux: run RUN_MAC_LINUX.sh).

Or manually:

    pip install -r requirements.txt
    python scripts/seed_samples.py        # loads DRAFT stories, then edit every TODO
    python -m streamlit run app.py        # opens http://localhost:8501

Tailor Resume tab: rewrites your resume to the JD using only facts already in your resume or approved stories (never invents skills or numbers).

Audit & Verify tab: checks grammar, structure and evidence, compares a tailored resume against your original, and makes you
confirm every number, certification, tool, framework and role in a claims register. The VERIFIED download unlocks only when there are
no blocking issues, every claim is confirmed and warnings are reviewed. Spelling and grammar checks are rule-based, so still read the
final text aloud once.

Interview Success tab: prep plan from your interview date, round-specific tips, story coverage, honest scripts for skills you lack,
questions to ask, checklists, delivery coach (pace and filler words), weak-topic drills, debrief log, thank-you email and a go/no-go check.

Test:  `python -m pytest -q`

Works fully offline in Demo mode. Add a Gemini key in the sidebar (or `.env`) only to let the AI reword replies.
Your resume, stories and tracker live in `data/` and are git-ignored. Do not remove that protection.
The guardrail blocks any generated number that is not in your resume or story bank.
