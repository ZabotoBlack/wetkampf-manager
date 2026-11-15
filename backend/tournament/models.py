from decimal import Decimal

from django.contrib.auth.models import AbstractUser
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from simple_history.models import HistoricalRecords


class CompetitionMode(models.TextChoices):
    P_STUFEN = "P_STUFEN", "P-Stufen"
    LK = "LK", "Leistungsklasse"


class Gender(models.TextChoices):
    MALE = "M", "Männlich"
    FEMALE = "F", "Weiblich"


class Apparatus(models.TextChoices):
    BODEN = "Boden", "Boden"
    PAUSCHENPFERD = "Pauschenpferd", "Pauschenpferd"
    RINGE = "Ringe", "Ringe"
    SPRUNG = "Sprung", "Sprung"
    BARREN = "Barren", "Barren"
    RECK = "Reck", "Reck"
    STUFENBARREN = "Stufenbarren", "Stufenbarren"
    BALKEN = "Balken", "Balken"


class User(AbstractUser):
    pin = models.CharField(max_length=12, unique=True, null=True, blank=True)

    def __str__(self):
        return self.username


class Club(models.Model):
    name = models.CharField(max_length=200, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Competition(models.Model):
    name = models.CharField(max_length=200)
    date = models.DateField(null=True, blank=True)
    mode = models.CharField(
        max_length=16,
        choices=CompetitionMode.choices,
        default=CompetitionMode.LK,
    )
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-date", "name"]

    def __str__(self):
        return self.name


class Team(models.Model):
    name = models.CharField(max_length=200)
    club = models.ForeignKey(Club, on_delete=models.CASCADE, related_name="teams")
    competition = models.ForeignKey(
        Competition, on_delete=models.CASCADE, related_name="teams"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.club})"


class Squad(models.Model):
    name = models.CharField(max_length=100)
    starting_apparatus = models.CharField(max_length=32, choices=Apparatus.choices)
    competition = models.ForeignKey(
        Competition, on_delete=models.CASCADE, related_name="squads"
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Gymnast(models.Model):
    name = models.CharField(max_length=200)
    gender = models.CharField(max_length=1, choices=Gender.choices)
    birth_year = models.PositiveIntegerField(null=True, blank=True)
    # null = "not given"; the API and frontend rely on null here.
    license_number = models.CharField(max_length=64, null=True, blank=True)  # noqa: DJ001
    competition_class = models.CharField(max_length=16, null=True, blank=True)  # noqa: DJ001
    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="gymnasts")
    squad = models.ForeignKey(
        Squad,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="gymnasts",
    )

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Role(models.Model):
    name = models.CharField(max_length=64, unique=True)

    def __str__(self):
        return self.name


class Permission(models.Model):
    name = models.CharField(max_length=128, unique=True)

    def __str__(self):
        return self.name


class RolePermission(models.Model):
    role = models.ForeignKey(
        Role, on_delete=models.CASCADE, related_name="role_permissions"
    )
    permission = models.ForeignKey(
        Permission, on_delete=models.CASCADE, related_name="role_permissions"
    )

    class Meta:
        unique_together = ("role", "permission")

    def __str__(self):
        return f"{self.role} → {self.permission}"


class UserContextRole(models.Model):
    """Scoped role: a user is a JUDGE for *this* apparatus at *this* competition."""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="context_roles"
    )
    role = models.ForeignKey(Role, on_delete=models.CASCADE)
    club = models.ForeignKey(Club, on_delete=models.SET_NULL, null=True, blank=True)
    competition = models.ForeignKey(
        Competition, on_delete=models.SET_NULL, null=True, blank=True
    )
    apparatus = models.CharField(  # noqa: DJ001 - null = valid for every apparatus
        max_length=32, choices=Apparatus.choices, null=True, blank=True
    )

    def __str__(self):
        return f"{self.user} as {self.role}"


class Score(models.Model):
    gymnast = models.ForeignKey(
        Gymnast, on_delete=models.CASCADE, related_name="scores"
    )
    apparatus = models.CharField(max_length=32, choices=Apparatus.choices)
    # Exact points with 3 decimals (domain.points); E-Note between 0 and 10.
    d_note = models.DecimalField(max_digits=6, decimal_places=3, default=0,
                                 validators=[MinValueValidator(0)])
    e_note = models.DecimalField(max_digits=6, decimal_places=3, default=0,
                                 validators=[MinValueValidator(0), MaxValueValidator(10)])
    neutral_deductions = models.DecimalField(max_digits=6, decimal_places=3, default=0,
                                             validators=[MinValueValidator(0)])
    final_score = models.DecimalField(max_digits=6, decimal_places=3, default=0)
    timestamp = models.DateTimeField(auto_now_add=True)
    judge = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scores_judged",
    )

    history = HistoricalRecords()

    class Meta:
        ordering = ["-timestamp"]

    def __str__(self):
        return f"{self.gymnast} @ {self.apparatus}: {self.final_score}"

    def save(self, *args, **kwargs):
        from .scoring import calculate_final

        # Values assigned in Python may still be int/float/str; normalise them through the
        # field (as the database would) before the domain computes the Endnote.
        for name in ("d_note", "e_note", "neutral_deductions"):
            field = self._meta.get_field(name)
            setattr(self, name, field.to_python(getattr(self, name)).quantize(Decimal("0.001")))
        self.final_score = calculate_final(
            mode=self.gymnast.team.competition.mode,
            d_note=self.d_note,
            e_note=self.e_note,
            neutral=self.neutral_deductions,
        )
        super().save(*args, **kwargs)
