"""Spec: the judging flow during the competition ("easy judging").

Source: plan §2.2. Each judge enters one number on their own device, the system
does the maths, D1 confirms. Seats log in by PIN (no accounts). Published scores
change only through a correction with a reason, and every change is audited.

Fixtures (tests/spec/conftest.py): a Balken panel with the LKM two-judge setup
D1 = E1 and D2 = E2. Start order: anna (W26, Balken P5), berta (W26, P7),
clara (WK35, LK3), dora (W26, P5).
"""
import pytest

from domain.actors import Actor, Role
from domain.errors import InvalidState, PendingRuleError, PermissionDenied
from domain.points import pts

pytestmark = pytest.mark.phase(1)


def e_marks(desk, seats, entry, apparatus, e1, e2, attempt=1):
    desk.submit_e(by=seats["D1"], entry_id=entry.id, apparatus=apparatus, deduction=e1, attempt=attempt)
    desk.submit_e(by=seats["D2"], entry_id=entry.id, apparatus=apparatus, deduction=e2, attempt=attempt)


# --- seat login --------------------------------------------------------------------

def test_every_seat_gets_a_unique_six_digit_pin(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Boden", durchgang=1,
                              seats={"D1": ["D1"], "D2": ["D2"], "E1": ["E1"], "E2": ["E2"]})
    pins = desk.issue_pins(by=head_judge, panel=panel)
    assert set(pins) == {"D1", "D2", "E1", "E2"}
    assert all(len(p) == 6 and p.isdigit() for p in pins.values())
    assert len(set(pins.values())) == 4


def test_login_binds_the_device_to_its_seat(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Balken", durchgang=2, seats={"D1": ["D1", "E1"]})
    actor = desk.login(desk.issue_pins(by=head_judge, panel=panel)["D1"])
    assert (actor.role, actor.apparatus, actor.durchgang, actor.seat) == (Role.JUDGE, "Balken", 2, "D1")
    assert actor.seat_roles == frozenset({"D1", "E1"})


def test_a_wrong_pin_is_rejected(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Balken", durchgang=1, seats={"D1": ["D1", "E1"]})
    pins = desk.issue_pins(by=head_judge, panel=panel)
    wrong = next(p for p in ("000000", "111111", "222222") if p not in pins.values())
    with pytest.raises(PermissionDenied):
        desk.login(wrong)


def test_reseating_invalidates_the_old_pin_and_device(desk, head_judge, balken, field):
    panel, seats = balken
    new_pin = desk.issue_pins(by=head_judge, panel=panel, seat="D2")["D2"]
    with pytest.raises(PermissionDenied):
        desk.submit_e(by=seats["D2"], entry_id=field.anna.id, apparatus="Balken", deduction="1.0")
    replacement = desk.login(new_pin)
    desk.submit_e(by=replacement, entry_id=field.anna.id, apparatus="Balken", deduction="1.0")


def test_a_forged_seat_actor_is_rejected(desk, balken, field):
    forged = Actor(role=Role.JUDGE, name="Fake", apparatus="Balken", durchgang=1,
                   panel=balken[0], seat="D1", seat_roles=frozenset({"D1", "E1"}), session="guess")
    with pytest.raises(PermissionDenied):
        desk.submit_e(by=forged, entry_id=field.anna.id, apparatus="Balken", deduction="1.0")


def test_only_head_judge_or_organiser_manage_panels(desk, club_a, secretary):
    for actor in (club_a, secretary):
        with pytest.raises(PermissionDenied):
            desk.create_panel(by=actor, apparatus="Balken", durchgang=1, seats={"D1": ["D1", "E1"]})


@pytest.mark.parametrize("seats", [
    {"E1": ["E1"], "E2": ["E2"]},                                   # no D1
    {"D1": ["D1"]},                                                 # no E-judge
    {"D1": ["D1", "E1"], "D2": ["D2", "E1"]},                       # E1 twice
    {"D1": ["D1", "E1"], "D2": ["D2", "E2"], "E3": ["E3"]},         # 3 E-judges: not a GTw panel
    {"D1": ["D1", "E5"]},                                           # unknown role
])
def test_invalid_panel_compositions_are_rejected(desk, head_judge, seats):
    with pytest.raises(ValueError):
        desk.create_panel(by=head_judge, apparatus="Balken", durchgang=1, seats=seats)


# --- the queue ---------------------------------------------------------------------

def test_queue_follows_the_start_order_and_moves_on_after_confirm(desk, balken, field):
    panel, seats = balken
    assert desk.current(panel) == field.anna.id
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.2")
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    assert desk.current(panel) == field.berta.id


def test_d1_defers_a_gymnast_to_the_end_of_the_queue(desk, balken, field):
    panel, seats = balken
    with pytest.raises(PermissionDenied):
        desk.defer(by=seats["D2"], panel=panel, entry_id=field.anna.id)
    desk.defer(by=seats["D1"], panel=panel, entry_id=field.anna.id)
    assert desk.current(panel) == field.berta.id
    for gymnast in (field.berta, field.clara, field.dora):
        desk.mark_not_started(by=seats["D1"], panel=panel, entry_id=gymnast.id)
    assert desk.current(panel) == field.anna.id


def test_not_started_gymnasts_leave_the_queue(desk, balken, field):
    panel, seats = balken
    desk.mark_not_started(by=seats["D1"], panel=panel, entry_id=field.anna.id)
    assert desk.status(entry_id=field.anna.id, apparatus="Balken") == "not_started"
    assert desk.current(panel) == field.berta.id


def test_queue_is_empty_when_everyone_is_done(desk, balken, field):
    panel, seats = balken
    for gymnast in (field.anna, field.berta, field.clara, field.dora):
        desk.mark_not_started(by=seats["D1"], panel=panel, entry_id=gymnast.id)
    assert desk.current(panel) is None


# --- E-judges ----------------------------------------------------------------------

def test_e_judges_do_not_see_other_marks_before_submitting(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Boden", durchgang=1,
                              seats={"D1": ["D1"], "E1": ["E1"], "E2": ["E2"]})
    desk.set_start_order(by=head_judge, panel=panel, entry_ids=[field.anna.id])
    seats = {s: desk.login(p) for s, p in desk.issue_pins(by=head_judge, panel=panel).items()}
    desk.submit_e(by=seats["E1"], entry_id=field.anna.id, apparatus="Boden", deduction="1.0")

    before = desk.view(by=seats["E2"], entry_id=field.anna.id, apparatus="Boden")
    assert before.marks == {}
    assert before.e is None and before.final is None
    assert before.missing == ("E2",)

    desk.submit_e(by=seats["E2"], entry_id=field.anna.id, apparatus="Boden", deduction="1.4")
    after = desk.view(by=seats["E2"], entry_id=field.anna.id, apparatus="Boden")
    assert after.marks == {"E1": pts("1.0"), "E2": pts("1.4")}

    d1_view = desk.view(by=seats["D1"], entry_id=field.anna.id, apparatus="Boden")
    assert d1_view.e == pts("8.8") and d1_view.final == pts("14.8")


def test_d1_sees_marks_as_they_arrive(desk, balken, field):
    panel, seats = balken
    desk.submit_e(by=seats["D2"], entry_id=field.anna.id, apparatus="Balken", deduction="1.2")
    view = desk.view(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    assert view.marks == {"E2": pts("1.2")}
    assert view.missing == ("E1",)
    assert view.e is None


@pytest.mark.parametrize("deduction, error", [
    ("-0.1", ValueError), ("10.1", ValueError), ("0.03", ValueError), (1.0, TypeError),
])
def test_invalid_deductions_are_rejected(desk, balken, field, deduction, error):
    panel, seats = balken
    with pytest.raises(error):
        desk.submit_e(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", deduction=deduction)


def test_a_judge_can_only_mark_at_their_own_apparatus(desk, all_panels, field):
    boden_d1 = all_panels["Boden"][1]["D1"]
    with pytest.raises(PermissionDenied):
        desk.submit_e(by=boden_d1, entry_id=field.anna.id, apparatus="Balken", deduction="1.0")


def test_a_seat_without_e_role_cannot_give_e_marks(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Boden", durchgang=1,
                              seats={"D1": ["D1"], "D2": ["D2"], "E1": ["E1"], "E2": ["E2"]})
    desk.set_start_order(by=head_judge, panel=panel, entry_ids=[field.anna.id])
    d2 = desk.login(desk.issue_pins(by=head_judge, panel=panel)["D2"])
    with pytest.raises(PermissionDenied):
        desk.submit_e(by=d2, entry_id=field.anna.id, apparatus="Boden", deduction="1.0")


def test_marks_only_for_gymnasts_in_the_panels_start_order(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Boden", durchgang=1, seats={"D1": ["D1", "E1"]})
    desk.set_start_order(by=head_judge, panel=panel, entry_ids=[field.anna.id])
    d1 = desk.login(desk.issue_pins(by=head_judge, panel=panel)["D1"])
    with pytest.raises(ValueError):
        desk.submit_e(by=d1, entry_id=field.berta.id, apparatus="Boden", deduction="1.0")


def test_an_e_judge_may_change_the_mark_until_d1_confirms(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.2")
    desk.submit_e(by=seats["D2"], entry_id=field.anna.id, apparatus="Balken", deduction="1.4")
    score = desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    assert score.e == pts("8.8")


def test_resending_with_the_same_key_is_idempotent(desk, balken, field):
    """Devices re-send queued input after a Wi-Fi drop (plan §2.2.9)."""
    panel, seats = balken
    for _ in range(2):
        desk.submit_e(by=seats["D2"], entry_id=field.anna.id, apparatus="Balken", deduction="1.2", key="k-1")
    assert [a.action for a in desk.audit_log(entry_id=field.anna.id, apparatus="Balken")] == ["e_mark"]
    with pytest.raises(ValueError):
        desk.submit_e(by=seats["D2"], entry_id=field.anna.id, apparatus="Balken", deduction="1.5", key="k-1")


def test_tolerance_warning_does_not_block_confirm(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.6")
    assert "E_TOLERANCE" in desk.view(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken").warnings
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")

    e_marks(desk, seats, field.berta, "Balken", "1.0", "1.5")
    assert desk.view(by=seats["D1"], entry_id=field.berta.id, apparatus="Balken").warnings == ()


# --- D1: P-Stufen ------------------------------------------------------------------

def test_p_stufen_d_is_prefilled_with_the_declared_level(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    score = desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    assert (score.d, score.e, score.neutral, score.final) == (pts(5), pts("8.8"), pts(0), pts("13.8"))


def test_d1_applies_wde_and_neutral_deductions(desk, balken, field):
    panel, seats = balken
    desk.set_p_difficulty(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken",
                          level="P5", wde=["0.5", "1.0"])
    desk.set_neutral(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", value="0.3")
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    score = desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    assert (score.d, score.neutral, score.final) == (pts("3.5"), pts("0.3"), pts("12.0"))


def test_d1_records_a_different_performed_level_if_the_class_allows_it(desk, balken, field):
    panel, seats = balken
    desk.set_p_difficulty(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", level="P6")
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.0")
    assert desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken").d == pts(6)
    with pytest.raises(ValueError):   # W26 Balken allows P4–P9
        desk.set_p_difficulty(by=seats["D1"], entry_id=field.berta.id, apparatus="Balken", level="P3")


def test_only_d1_sets_d_and_neutral_and_confirms(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.0")
    d2 = seats["D2"]
    with pytest.raises(PermissionDenied):
        desk.set_p_difficulty(by=d2, entry_id=field.anna.id, apparatus="Balken", level="P5")
    with pytest.raises(PermissionDenied):
        desk.set_neutral(by=d2, entry_id=field.anna.id, apparatus="Balken", value="0.1")
    with pytest.raises(PermissionDenied):
        desk.confirm(by=d2, entry_id=field.anna.id, apparatus="Balken")


def test_confirm_needs_every_e_mark(desk, balken, field):
    panel, seats = balken
    desk.submit_e(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", deduction="1.0")
    with pytest.raises(InvalidState):
        desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")


# --- D1: Kür modifiziert (direct D entry in phase 1) -------------------------------

def test_kuer_needs_d_entered_before_confirm(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.clara, "Balken", "1.5", "1.7")
    with pytest.raises(InvalidState):
        desk.confirm(by=seats["D1"], entry_id=field.clara.id, apparatus="Balken")
    desk.set_d(by=seats["D1"], entry_id=field.clara.id, apparatus="Balken", value="5.4")
    score = desk.confirm(by=seats["D1"], entry_id=field.clara.id, apparatus="Balken")
    assert (score.d, score.e, score.final) == (pts("5.4"), pts("8.4"), pts("13.8"))


# --- vault -------------------------------------------------------------------------

def test_p_vault_d_comes_from_the_catalogue_and_the_better_vault_counts(desk, all_panels, field):
    panel, seats = all_panels["Sprung"]
    e_marks(desk, seats, field.anna, "Sprung", "1.5", "1.5", attempt=1)   # 6.0 + 8.5 = 14.5
    e_marks(desk, seats, field.anna, "Sprung", "1.0", "1.2", attempt=2)   # 6.0 + 8.9 = 14.9
    score = desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Sprung")
    assert (score.d, score.e, score.final) == (pts(6), pts("8.9"), pts("14.9"))


def test_a_single_judged_vault_counts_alone(desk, all_panels, field):
    panel, seats = all_panels["Sprung"]
    e_marks(desk, seats, field.anna, "Sprung", "1.5", "1.5", attempt=1)
    assert desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Sprung").final == pts("14.5")


def test_a_half_judged_second_vault_blocks_confirm(desk, all_panels, field):
    panel, seats = all_panels["Sprung"]
    e_marks(desk, seats, field.anna, "Sprung", "1.5", "1.5", attempt=1)
    desk.submit_e(by=seats["D1"], entry_id=field.anna.id, apparatus="Sprung", deduction="1.0", attempt=2)
    with pytest.raises(InvalidState):
        desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Sprung")


def test_only_two_vaults_and_only_one_attempt_elsewhere(desk, all_panels, field):
    sprung_d1 = all_panels["Sprung"][1]["D1"]
    balken_d1 = all_panels["Balken"][1]["D1"]
    with pytest.raises(ValueError):
        desk.submit_e(by=sprung_d1, entry_id=field.anna.id, apparatus="Sprung", deduction="1.0", attempt=3)
    with pytest.raises(ValueError):
        desk.submit_e(by=balken_d1, entry_id=field.anna.id, apparatus="Balken", deduction="1.0", attempt=2)


def test_d1_records_the_vault_actually_shown(desk, all_panels, field):
    panel, seats = all_panels["Sprung"]
    desk.set_vault(by=seats["D1"], entry_id=field.anna.id, code="P5B", attempt=1)
    e_marks(desk, seats, field.anna, "Sprung", "1.0", "1.0", attempt=1)
    assert desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Sprung").d == pts(5)
    with pytest.raises(ValueError):   # W26 Sprung allows S4, P5B, P6–P9B, not P1
        desk.set_vault(by=seats["D1"], entry_id=field.berta.id, code="P1", attempt=1)


def test_a_vault_without_a_known_d_value_is_not_guessed(desk, all_panels, field):
    panel, seats = all_panels["Sprung"]
    desk.set_vault(by=seats["D1"], entry_id=field.anna.id, code="S4", attempt=1)
    e_marks(desk, seats, field.anna, "Sprung", "1.0", "1.0", attempt=1)
    with pytest.raises(PendingRuleError):
        desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Sprung")


def test_kuer_vault_d_is_entered_per_attempt(desk, all_panels, field):
    panel, seats = all_panels["Sprung"]
    for attempt, d, e1, e2 in ((1, "4.0", "1.0", "1.0"), (2, "4.4", "1.5", "1.5")):
        desk.set_d(by=seats["D1"], entry_id=field.clara.id, apparatus="Sprung", value=d, attempt=attempt)
        e_marks(desk, seats, field.clara, "Sprung", e1, e2, attempt=attempt)
    assert desk.confirm(by=seats["D1"], entry_id=field.clara.id, apparatus="Sprung").final == pts("13.0")


# --- confirm, publish, live push ---------------------------------------------------

def test_scores_are_public_only_after_confirm(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    assert desk.published(entry_id=field.anna.id, apparatus="Balken") is None
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    assert desk.published(entry_id=field.anna.id, apparatus="Balken").final == pts("13.8")
    assert desk.status(entry_id=field.anna.id, apparatus="Balken") == "confirmed"


def test_a_confirmed_score_is_locked(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    with pytest.raises(InvalidState):
        desk.submit_e(by=seats["D2"], entry_id=field.anna.id, apparatus="Balken", deduction="0.5")
    with pytest.raises(InvalidState):
        desk.set_neutral(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", value="0.1")
    with pytest.raises(InvalidState):
        desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")


def test_live_events_for_the_panel_and_the_scoreboard(desk, balken, field):
    panel, seats = balken
    _, cursor = desk.events_since(0)
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    events, cursor2 = desk.events_since(cursor)
    assert cursor2 > cursor
    published = [e for e in events if e.type == "score_published"]
    assert len(published) == 1
    assert published[0].entry_id == field.anna.id
    assert published[0].data["apparatus"] == "Balken" and published[0].data["final"] == pts("13.8")
    changed = [e for e in events if e.type == "current_changed"]
    assert changed[-1].panel == panel and changed[-1].entry_id == field.berta.id
    for event in events:   # individual judge marks never leave the panel
        assert not {"E1", "E2", "E3", "E4", "marks"} & set(event.data)


def test_start_signal_at_boden_plays_the_registered_music(desk, registration, club_a, all_panels, field):
    registration.attach_music(by=club_a, entry_id=field.anna.id, filename="kuer.mp3", content=b"ID3" + b"\x00" * 64)
    boden, seats = all_panels["Boden"]
    _, cursor = desk.events_since(0)
    desk.start_signal(by=seats["D1"], panel=boden)
    events, _ = desk.events_since(cursor)
    assert [(e.type, e.entry_id, e.data["music"]) for e in events] == [
        ("start_signal", field.anna.id, "TSV-Alpha_Albrecht_Anna.mp3")]
    with pytest.raises(PermissionDenied):
        desk.start_signal(by=seats["D2"], panel=boden)


# --- corrections and audit ---------------------------------------------------------

def confirmed_anna(desk, balken, field):
    panel, seats = balken
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    return seats


def test_d1_corrects_a_published_score_with_a_reason(desk, balken, field, clock):
    seats = confirmed_anna(desk, balken, field)
    clock.advance(minutes=5)
    score = desk.correct(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken",
                         reason="schriftliche Anfrage", d="4.5")
    assert score.final == pts("13.3")
    assert desk.published(entry_id=field.anna.id, apparatus="Balken").final == pts("13.3")
    last = desk.audit_log(entry_id=field.anna.id, apparatus="Balken")[-1]
    assert (last.action, last.field, last.old, last.new, last.reason, last.actor, last.at) == (
        "correction", "d", pts(5), pts("4.5"), "schriftliche Anfrage", seats["D1"].name, clock.now)


def test_head_judge_and_appeals_panel_may_correct(desk, balken, field, head_judge, appeals):
    confirmed_anna(desk, balken, field)
    desk.correct(by=head_judge, entry_id=field.anna.id, apparatus="Balken", reason="Anfrage", neutral="0.1")
    score = desk.correct(by=appeals, entry_id=field.anna.id, apparatus="Balken", reason="Schiedsgericht",
                         e_marks={"E2": "1.0"})
    assert (score.e, score.neutral, score.final) == (pts("9.0"), pts("0.1"), pts("13.9"))


def test_nobody_else_may_correct(desk, balken, field, all_panels, organiser, club_a, secretary):
    seats = confirmed_anna(desk, balken, field)
    other_d1 = all_panels["Boden"][1]["D1"]
    for actor in (seats["D2"], other_d1, organiser, club_a, secretary):
        with pytest.raises(PermissionDenied):
            desk.correct(by=actor, entry_id=field.anna.id, apparatus="Balken", reason="x", d="4.0")


def test_a_correction_needs_a_reason_and_a_published_score(desk, balken, field):
    seats = confirmed_anna(desk, balken, field)
    with pytest.raises(ValueError):
        desk.correct(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", reason=" ", d="4.0")
    with pytest.raises(InvalidState):
        desk.correct(by=seats["D1"], entry_id=field.berta.id, apparatus="Balken", reason="x", d="4.0")


def test_a_correction_is_pushed_to_the_scoreboard(desk, balken, field):
    seats = confirmed_anna(desk, balken, field)
    _, cursor = desk.events_since(0)
    desk.correct(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", reason="Anfrage", d="4.5")
    events, _ = desk.events_since(cursor)
    assert [(e.type, e.entry_id, e.data["final"]) for e in events] == [
        ("score_corrected", field.anna.id, pts("13.3"))]


def test_every_step_is_audited_with_actor_and_time(desk, balken, field, clock):
    panel, seats = balken
    desk.set_neutral(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken", value="0.1")
    e_marks(desk, seats, field.anna, "Balken", "1.0", "1.4")
    clock.advance(seconds=30)
    desk.confirm(by=seats["D1"], entry_id=field.anna.id, apparatus="Balken")
    log = desk.audit_log(entry_id=field.anna.id, apparatus="Balken")
    assert [(a.action, a.actor) for a in log] == [
        ("neutral", seats["D1"].name),
        ("e_mark", seats["D1"].name),
        ("e_mark", seats["D2"].name),
        ("confirm", seats["D1"].name),
    ]
    assert log[-1].at == clock.now


# --- fallback: secretary enters the paper judge sheets ------------------------------

def paper_panel(desk, head_judge, field):
    panel = desk.create_panel(by=head_judge, apparatus="Balken", durchgang=1,
                              seats={"D1": ["D1", "E1"], "D2": ["D2", "E2"]}, mode="paper")
    desk.set_start_order(by=head_judge, panel=panel, entry_ids=[field.anna.id, field.clara.id])
    return panel


def test_secretary_enters_paper_sheets_and_confirms(desk, head_judge, secretary, field):
    paper_panel(desk, head_judge, field)
    desk.paper_entry(by=secretary, entry_id=field.anna.id, apparatus="Balken",
                     e_marks={"E1": "1.0", "E2": "1.4"}, neutral="0.1")
    score = desk.confirm(by=secretary, entry_id=field.anna.id, apparatus="Balken")
    assert score.final == pts("13.7")
    desk.paper_entry(by=secretary, entry_id=field.clara.id, apparatus="Balken",
                     e_marks={"E1": "1.5", "E2": "1.7"}, d="5.4")
    assert desk.confirm(by=secretary, entry_id=field.clara.id, apparatus="Balken").final == pts("13.8")
    assert [a.actor for a in desk.audit_log(entry_id=field.anna.id, apparatus="Balken")] == [
        secretary.name, secretary.name]


def test_paper_panels_have_no_seat_pins(desk, head_judge, field):
    panel = paper_panel(desk, head_judge, field)
    with pytest.raises(InvalidState):
        desk.issue_pins(by=head_judge, panel=panel)


def test_paper_entry_is_only_for_paper_panels_and_the_secretary(desk, balken, secretary, club_a, head_judge, field):
    with pytest.raises(InvalidState):
        desk.paper_entry(by=secretary, entry_id=field.anna.id, apparatus="Balken", e_marks={"E1": "1.0", "E2": "1.0"})
    paper = desk.create_panel(by=head_judge, apparatus="Boden", durchgang=1, seats={"D1": ["D1", "E1"]}, mode="paper")
    desk.set_start_order(by=head_judge, panel=paper, entry_ids=[field.anna.id])
    with pytest.raises(PermissionDenied):
        desk.paper_entry(by=club_a, entry_id=field.anna.id, apparatus="Boden", e_marks={"E1": "1.0"})
