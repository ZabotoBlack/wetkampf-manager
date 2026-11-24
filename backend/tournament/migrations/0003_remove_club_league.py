# The club-league API (/api/) was removed; only the User model stays (AUTH_USER_MODEL).
from django.db import migrations

# Children before parents, so no foreign key points at a deleted table.
LEAGUE_MODELS = [
    "UserContextRole", "RolePermission", "Role", "Permission",
    "HistoricalScore", "Score", "Gymnast", "Squad", "Team", "Competition", "Club",
]


class Migration(migrations.Migration):

    dependencies = [
        ("tournament", "0002_score_points_three_decimals"),
    ]

    operations = [
        *(migrations.DeleteModel(name=name) for name in LEAGUE_MODELS),
        migrations.RemoveField(model_name="user", name="pin"),
    ]
