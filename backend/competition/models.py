"""Storage for the competition workflow.

Competition state is not stored relationally: it is the replay of the append-only
journal (one row per accepted domain command, see runtime.py), plus binary blobs
(Boden music) referenced by SHA-256. The journal doubles as audit trail and export.
"""
from django.conf import settings
from django.db import models


class CompetitionRecord(models.Model):
    id = models.CharField(primary_key=True, max_length=64)
    name = models.CharField(max_length=200)
    config_yaml = models.TextField()
    registration_deadline = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wk_competitions"
        ordering = ["created_at"]

    def __str__(self):
        return self.name


class JournalEntry(models.Model):
    competition = models.ForeignKey(CompetitionRecord, on_delete=models.CASCADE, related_name="journal")
    seq = models.PositiveIntegerField()
    at = models.DateTimeField()
    actor = models.JSONField(default=dict)
    command = models.CharField(max_length=64)
    args = models.JSONField(default=dict)
    result = models.JSONField(null=True, blank=True)

    class Meta:
        db_table = "wk_journal"
        ordering = ["competition", "seq"]
        constraints = [models.UniqueConstraint(fields=["competition", "seq"], name="wk_journal_unique_seq")]

    def __str__(self):
        return f"{self.competition_id}#{self.seq} {self.command}"


class Blob(models.Model):
    sha256 = models.CharField(primary_key=True, max_length=64)
    content = models.BinaryField()

    class Meta:
        db_table = "wk_blobs"

    def __str__(self):
        return self.sha256


class StaffRole(models.TextChoices):
    ORGANISER = "organiser", "Wettkampfleitung"
    HEAD_JUDGE = "head_judge", "Oberkampfrichter"
    APPEALS = "appeals", "Einspruchsgericht"
    SECRETARY = "secretary", "Rechenbüro"


class StaffProfile(models.Model):
    """Role of a staff user in the competition workflow. A superuser without a profile
    acts as organiser."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="wk_staff")
    role = models.CharField(max_length=32, choices=StaffRole.choices)

    class Meta:
        db_table = "wk_staff"

    def __str__(self):
        return f"{self.user} ({self.get_role_display()})"


class ClubInvite(models.Model):
    """Registration link for one club. Only the SHA-256 of the token is stored."""

    token_hash = models.CharField(primary_key=True, max_length=64)
    competition = models.ForeignKey(CompetitionRecord, on_delete=models.CASCADE, related_name="invites")
    club = models.CharField(max_length=200)
    revoked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "wk_club_invites"

    def __str__(self):
        return f"{self.club} @ {self.competition_id}"
