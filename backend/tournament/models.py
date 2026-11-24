from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    """Login account of the competition office staff (see competition.models.StaffProfile).
    The app keeps its historical name "tournament": it owns AUTH_USER_MODEL."""

    def __str__(self):
        return self.username
