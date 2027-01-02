from django.conf import settings


def test_database_connections_are_not_kept_open():
    """Under ASGI they pile up until Postgres refuses everybody."""
    assert settings.DATABASES["default"]["CONN_MAX_AGE"] == 0
