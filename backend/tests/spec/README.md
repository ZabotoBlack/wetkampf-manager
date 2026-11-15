# Executable specification

These tests **are** the specification of the Turnwettkampf-Manager domain rules
(see `docs/competition-software-plan.md`). The software is correct when they pass.

Rules:

1. **Do not edit these files to make code pass.** Change the code instead.
2. Every test carries `@pytest.mark.phase(n)`. Tests for phases above `spec_phase`
   in `backend/pytest.ini` are skipped as "scheduled".
3. `@pytest.mark.pending("…")` marks a rule blocked by an open question. It needs
   an answer, not an implementation guess.
4. All files here, plus `backend/conftest.py` and `backend/tools/spec_lock.py`, are
   hashed in `SPEC.lock`. `test_spec_lock.py` fails on any unapproved change.
5. A spec change needs an explicit decision. Afterwards run
   `python tools/spec_lock.py update --reason "…"`, which also logs the change in
   `docs/spec-changelog.md`.
6. A new ruleset version (e.g. the DTB P-Stufen revision 2027) gets **new** spec
   files. Specs for older rulesets stay unchanged.

Test style: each test cites its source (Arbeitshilfe, Aufgabenbuch, Ausschreibung,
or a plan decision in §0) and uses only the public domain API (`domain.*`).

Workflow specs (registration, judging flow, results, rotation) use the service API
(`domain.registration`, `domain.judging`, `domain.rotation`), not HTTP. The HTTP and
database layers only translate requests into these calls and get ordinary tests
outside this folder.
