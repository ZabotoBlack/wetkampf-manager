# Spec changelog

Every approved change to the executable specification (`backend/tests/spec/`) is logged here by `tools/spec_lock.py update`.

## 2026-11-14: Initial specification v1: P-Stufen, KM w/m, rankings, teams, LKM Augsburg 2026
- added: `conftest.py`
- added: `tests/spec/README.md`
- added: `tests/spec/fixtures/lkm_augsburg_2026.yaml`
- added: `tests/spec/test_competition_lkm_augsburg.py`
- added: `tests/spec/test_points.py`
- added: `tests/spec/test_ranking.py`
- added: `tests/spec/test_scoring_core.py`
- added: `tests/spec/test_scoring_km_m.py`
- added: `tests/spec/test_scoring_km_w.py`
- added: `tests/spec/test_scoring_p_stufen.py`
- added: `tests/spec/test_spec_lock.py`
- added: `tests/spec/test_team.py`
- added: `tools/spec_lock.py`

## 2026-11-14: Spec v2: workflow (registration, judging flow, corrections/audit, results, rotation) + architecture rule; approved 14 Nov 2026
- added: `tests/spec/conftest.py`
- added: `tests/spec/test_architecture.py`
- added: `tests/spec/test_judging_flow.py`
- added: `tests/spec/test_registration.py`
- added: `tests/spec/test_results_flow.py`
- added: `tests/spec/test_rotation.py`
- changed: `tests/spec/README.md`

## 2026-11-14: Spec v3: Excel bulk import, certificates on pre-printed forms, results list as Excel; approved 14 Nov 2026
- added: `tests/spec/test_bulk_import.py`
- added: `tests/spec/test_certificates.py`
- added: `tests/spec/test_results_export.py`
