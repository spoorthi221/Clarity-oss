---
description: Save a walkthrough document after completing any task
---

After completing any non-trivial task (code changes, bug fixes, feature additions, refactors), always save a walkthrough to the project's `docs/walkthroughs/` directory.

1. Create the walkthrough file at `docs/walkthroughs/YYYY-MM-DD_<short-description>.md` using the current date and a 2-3 word kebab-case description of the work done.

2. The walkthrough should include:
   - **Title** — what was done
   - **What Changed** — list of files modified with brief descriptions and links
   - **Why** — the problem being solved or feature being added
   - **Validation** — any tests run, syntax checks, or manual verification results
   - **Data Flow / Architecture** (optional) — mermaid diagram if the change involves system-level wiring

3. Keep walkthroughs concise — aim for under 80 lines of markdown.

4. Also save to the artifact directory (`walkthrough.md`) as usual for the conversation UI.
