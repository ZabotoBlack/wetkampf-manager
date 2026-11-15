# CLAUDE.md

Project rules are in [.github/copilot-instructions.md](.github/copilot-instructions.md). They apply to Claude as well. The most important one:

**`backend/tests/spec/` is the frozen executable specification.** Never edit, skip or weaken those tests to make code pass. Spec changes need explicit approval from the user, then `python tools/spec_lock.py update --reason "..."` in `backend/`.

- Plan and scope: [docs/competition-software-plan.md](docs/competition-software-plan.md); CI: [docs/ci.md](docs/ci.md)
- Backend: Django (`backend/tournament`, `backend/competition`); domain rules in `backend/domain/`
- Run tests: `cd backend && pytest`; lint: `ruff check .`
