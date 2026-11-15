from django.apps import AppConfig


class CompetitionConfig(AppConfig):
    """Competition workflow (registration, judging, results) on the frozen domain rules."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "competition"
    verbose_name = "Wettkampf (Domain)"
