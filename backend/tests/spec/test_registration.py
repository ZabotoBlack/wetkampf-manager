"""Spec: registration in the app (club portal + organiser).

Sources: plan §2.1.3–2.1.5 and the LKM Augsburg 2026 Ausschreibung (§1.11):
deadline, late entries ("vereinzelte Nachmeldungen") only through the organiser,
1 judge per 5 gymnasts per club, Boden music named Verein_Nachname_Vorname.
Eligibility problems are warnings that the Wettkampfleitung can override (§2.1.4).
"""
from datetime import timedelta

import pytest

from domain.errors import PermissionDenied, RegistrationClosed
from domain.registration import MAX_MUSIC_BYTES, Registration, music_filename

pytestmark = pytest.mark.phase(1)

LEVELS = {"Sprung": "P6", "Barren": "P6", "Balken": "P5", "Boden": "P6"}
LK3 = {"Sprung": "LK3", "Barren": "LK3", "Balken": "LK3", "Boden": "LK3"}
ANNA = dict(first_name="Anna", last_name="Albrecht", birth_year=2015, class_code="W26", levels=LEVELS)
MP3 = b"ID3\x04\x00\x00" + b"\x00" * 100


def add(reg, actor, club="TSV Alpha", **overrides):
    return reg.add_entry(by=actor, club=club, **{**ANNA, **overrides})


# --- opening and deadline ----------------------------------------------------------

def test_nobody_can_register_before_registration_is_opened(lkm, clock, deadline, organiser, club_a):
    reg = Registration(lkm, deadline=deadline, clock=clock)
    with pytest.raises(RegistrationClosed):
        add(reg, club_a)
    with pytest.raises(RegistrationClosed):
        add(reg, organiser)


def test_only_the_organiser_opens_registration(lkm, clock, deadline, club_a, head_judge):
    reg = Registration(lkm, deadline=deadline, clock=clock)
    for actor in (club_a, head_judge):
        with pytest.raises(PermissionDenied):
            reg.open(by=actor)


def test_club_registers_its_own_gymnast(registration, club_a):
    entry = add(registration, club_a)
    assert (entry.club, entry.class_code, entry.levels) == ("TSV Alpha", "W26", LEVELS)
    assert entry.late is False
    assert entry.issues == ()
    assert [e.id for e in registration.entries()] == [entry.id]
    assert registration.entry(entry.id) == entry


def test_club_cannot_register_for_another_club(registration, club_a):
    with pytest.raises(PermissionDenied):
        add(registration, club_a, club="TV Beta")


@pytest.mark.parametrize("role", ["head_judge", "secretary", "appeals"])
def test_judging_roles_cannot_register_gymnasts(registration, request, role):
    with pytest.raises(PermissionDenied):
        add(registration, request.getfixturevalue(role))


def test_the_deadline_minute_itself_is_still_open(registration, club_a, clock, deadline):
    clock.now = deadline
    add(registration, club_a)


def test_club_cannot_register_after_the_deadline(registration, club_a, clock, deadline):
    clock.now = deadline + timedelta(minutes=1)
    with pytest.raises(RegistrationClosed):
        add(registration, club_a)


def test_organiser_adds_late_entries_after_the_deadline(registration, organiser, clock, deadline):
    clock.now = deadline + timedelta(days=3)
    assert add(registration, organiser).late is True


def test_unknown_class_is_rejected(registration, club_a):
    with pytest.raises(ValueError):
        add(registration, club_a, class_code="W99")


# --- eligibility: warnings, not rejections -----------------------------------------

def test_eligibility_problems_are_stored_as_issues(registration, club_a):
    entry = add(registration, club_a, birth_year=2012, levels={**LEVELS, "Balken": "P3"})
    assert {(i.code, i.apparatus) for i in entry.issues} == {
        ("BIRTH_YEAR_NOT_IN_CLASS", None),
        ("LEVEL_NOT_ALLOWED", "Balken"),
    }
    assert [e.id for e in registration.entries_with_issues()] == [entry.id]


def test_organiser_overrides_an_issue_with_a_reason(registration, club_a, organiser, clock):
    entry = add(registration, club_a, levels={**LEVELS, "Balken": "P3"})
    updated = registration.override_issue(by=organiser, entry_id=entry.id, code="LEVEL_NOT_ALLOWED",
                                          apparatus="Balken", reason="Absprache mit dem Turngau")
    assert updated.issues == ()
    assert registration.entries_with_issues() == []
    last = registration.audit_log()[-1]
    assert (last.action, last.actor, last.at, last.reason) == (
        "override_issue", organiser.name, clock.now, "Absprache mit dem Turngau")


def test_only_the_organiser_overrides_issues(registration, club_a):
    entry = add(registration, club_a, levels={**LEVELS, "Balken": "P3"})
    with pytest.raises(PermissionDenied):
        registration.override_issue(by=club_a, entry_id=entry.id, code="LEVEL_NOT_ALLOWED",
                                    apparatus="Balken", reason="bitte")


@pytest.mark.parametrize("code, apparatus, reason", [
    ("LEVEL_NOT_ALLOWED", "Balken", "   "),          # no reason
    ("LEVEL_NOT_ALLOWED", "Boden", "ok"),            # no such issue on Boden
    ("BIRTH_YEAR_NOT_IN_CLASS", None, "ok"),         # no such issue at all
])
def test_override_needs_an_existing_issue_and_a_reason(registration, club_a, organiser, code, apparatus, reason):
    entry = add(registration, club_a, levels={**LEVELS, "Balken": "P3"})
    with pytest.raises(ValueError):
        registration.override_issue(by=organiser, entry_id=entry.id, code=code, apparatus=apparatus, reason=reason)


# --- changes and withdrawals -------------------------------------------------------

def test_club_changes_declared_levels_until_the_deadline(registration, club_a, clock, deadline):
    entry = add(registration, club_a)
    updated = registration.update_levels(by=club_a, entry_id=entry.id, levels={**LEVELS, "Balken": "P6"})
    assert updated.levels["Balken"] == "P6"
    clock.now = deadline + timedelta(minutes=1)
    with pytest.raises(RegistrationClosed):
        registration.update_levels(by=club_a, entry_id=entry.id, levels=LEVELS)


def test_a_level_change_is_checked_again(registration, club_a):
    entry = add(registration, club_a)
    updated = registration.update_levels(by=club_a, entry_id=entry.id, levels={**LEVELS, "Balken": "P3"})
    assert [(i.code, i.apparatus) for i in updated.issues] == [("LEVEL_NOT_ALLOWED", "Balken")]


def test_organiser_changes_levels_after_the_deadline(registration, club_a, organiser, clock, deadline):
    entry = add(registration, club_a)
    clock.now = deadline + timedelta(days=1)
    assert registration.update_levels(by=organiser, entry_id=entry.id,
                                      levels={**LEVELS, "Boden": "P7"}).levels["Boden"] == "P7"


def test_club_cannot_change_or_withdraw_another_clubs_entry(registration, club_a, club_b):
    entry = add(registration, club_a)
    with pytest.raises(PermissionDenied):
        registration.update_levels(by=club_b, entry_id=entry.id, levels=LEVELS)
    with pytest.raises(PermissionDenied):
        registration.withdraw(by=club_b, entry_id=entry.id)


def test_club_withdraws_its_own_entry(registration, club_a):
    entry = add(registration, club_a)
    registration.withdraw(by=club_a, entry_id=entry.id)
    assert registration.entries() == []


# --- judges and the judge quota ----------------------------------------------------

def test_judge_quota_is_one_judge_per_five_gymnasts_per_club(registration, club_a, club_b):
    for i in range(6):
        add(registration, club_a, first_name=f"Turnerin{i}")
    add(registration, club_b, club="TV Beta")
    registration.add_judge(by=club_a, club="TSV Alpha", name="Kim Richter", area="P",
                           license="C-Lizenz", excluded_apparatus="Balken")
    quota = registration.judge_quota()
    alpha, beta = quota["TSV Alpha"], quota["TV Beta"]
    assert (alpha.required, alpha.registered, alpha.fulfilled) == (2, 1, False)
    assert (beta.required, beta.registered, beta.fulfilled) == (1, 0, False)


def test_withdrawn_entries_do_not_count_for_the_quota(registration, club_a):
    entries = [add(registration, club_a, first_name=f"Turnerin{i}") for i in range(6)]
    registration.withdraw(by=club_a, entry_id=entries[0].id)
    assert registration.judge_quota()["TSV Alpha"].required == 1


@pytest.mark.parametrize("area, excluded", [("X", None), ("P", "Ringe")])
def test_judge_area_and_excluded_apparatus_are_validated(registration, club_a, area, excluded):
    with pytest.raises(ValueError):
        registration.add_judge(by=club_a, club="TSV Alpha", name="Kim Richter", area=area,
                               license="C-Lizenz", excluded_apparatus=excluded)


def test_club_registers_judges_only_for_itself(registration, club_a):
    with pytest.raises(PermissionDenied):
        registration.add_judge(by=club_a, club="TV Beta", name="Kim Richter", area="LK", license="C-Lizenz")


# --- Boden music -------------------------------------------------------------------

def test_music_file_name_follows_the_ausschreibung():
    assert music_filename("TSV Göggingen", "Müller", "Anna Lena", ".MP3") == "TSV-Goeggingen_Mueller_Anna-Lena.mp3"
    assert music_filename("SV Untermeitingen e.V.", "Weiß", "Zoë", ".wav") == "SV-Untermeitingen-e-V_Weiss_Zoe.wav"


def test_music_file_name_cannot_escape_the_music_folder():
    name = music_filename("../../etc", "a/b", "c\\d", ".mp3")
    assert "/" not in name and "\\" not in name and ".." not in name


def test_club_uploads_boden_music_for_its_gymnast(registration, club_a):
    entry = add(registration, club_a)
    stored = registration.attach_music(by=club_a, entry_id=entry.id, filename="meine kür.mp3", content=MP3)
    assert stored == "TSV-Alpha_Albrecht_Anna.mp3"
    assert registration.entry(entry.id).music == stored


@pytest.mark.parametrize("filename, content", [
    ("a.wav", b"RIFF\x24\x00\x00\x00WAVEfmt "),
    ("a.m4a", b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00"),
    ("a.mp3", b"\xff\xfb\x90\x00" + b"\x00" * 16),
])
def test_mp3_wav_and_m4a_are_accepted(registration, club_a, filename, content):
    entry = add(registration, club_a)
    stored = registration.attach_music(by=club_a, entry_id=entry.id, filename=filename, content=content)
    assert stored.endswith(filename[1:])


@pytest.mark.parametrize("filename, content", [
    ("kuer.exe", MP3),                              # not an audio extension
    ("kuer.mp3", b"MZ\x90\x00" + b"\x00" * 100),     # renamed executable
    ("kuer.mp3", b""),                              # empty file
])
def test_only_real_audio_files_are_accepted(registration, club_a, filename, content):
    entry = add(registration, club_a)
    with pytest.raises(ValueError):
        registration.attach_music(by=club_a, entry_id=entry.id, filename=filename, content=content)


def test_music_size_is_limited(registration, club_a):
    entry = add(registration, club_a)
    with pytest.raises(ValueError):
        registration.attach_music(by=club_a, entry_id=entry.id, filename="kuer.mp3",
                                  content=b"ID3" + b"\x00" * MAX_MUSIC_BYTES)


def test_club_cannot_upload_music_for_another_club(registration, club_a, club_b):
    entry = add(registration, club_a)
    with pytest.raises(PermissionDenied):
        registration.attach_music(by=club_b, entry_id=entry.id, filename="kuer.mp3", content=MP3)


# --- start numbers -----------------------------------------------------------------

def test_start_numbers_follow_class_order_then_name(registration, club_a, club_b, organiser):
    clara = add(registration, club_a, first_name="Clara", last_name="Christl", birth_year=2012,
                class_code="WK35", levels=LK3)
    berta = add(registration, club_b, club="TV Beta", first_name="Berta", last_name="Brandl")
    anna = add(registration, club_a)
    registration.assign_start_numbers(by=organiser)
    numbers = {e.id: e.start_number for e in registration.entries()}
    assert [numbers[anna.id], numbers[berta.id], numbers[clara.id]] == [1, 2, 3]


def test_late_entries_get_the_next_free_start_number(registration, club_a, organiser, clock, deadline):
    first = add(registration, club_a)
    second = add(registration, club_a, first_name="Berta")
    registration.assign_start_numbers(by=organiser)
    clock.now = deadline + timedelta(days=1)
    late = add(registration, organiser, first_name="Aaron")   # alphabetically first, but late
    registration.assign_start_numbers(by=organiser)
    numbers = {e.id: e.start_number for e in registration.entries()}
    assert (numbers[first.id], numbers[second.id], numbers[late.id]) == (1, 2, 3)


def test_only_the_organiser_assigns_start_numbers(registration, club_a):
    with pytest.raises(PermissionDenied):
        registration.assign_start_numbers(by=club_a)
