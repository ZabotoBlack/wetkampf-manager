"""Request bodies. Point values travel as strings ("1.2", "13.800"), never as numbers."""
from django.utils.dateparse import parse_datetime
from rest_framework import serializers

from .models import StaffRole

POINTS = {"min_length": 1, "max_length": 12}


def _limited_dict(max_items: int, field_options: dict | None = None, **child):
    def check(value):
        if value is not None and len(value) > max_items:
            raise serializers.ValidationError(f"at most {max_items} items")
    return serializers.DictField(child=serializers.CharField(**child), validators=[check], **(field_options or {}))


class StaffLogin(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(max_length=256, trim_whitespace=False)


class ClubLogin(serializers.Serializer):
    token = serializers.CharField(min_length=16, max_length=200)


class SeatLogin(serializers.Serializer):
    competition_id = serializers.CharField(min_length=3, max_length=64)
    pin = serializers.RegexField(r"^\d{6}$")


class StaffCreate(serializers.Serializer):
    username = serializers.RegexField(r"^[A-Za-z0-9_.-]{3,64}$")
    password = serializers.CharField(min_length=12, max_length=256, trim_whitespace=False)
    role = serializers.ChoiceField(choices=StaffRole.choices)


class AwareDateTimeField(serializers.DateTimeField):
    """ISO 8601 with an explicit offset. A naive time would silently be read as server
    time (UTC) and shift a German deadline by one or two hours."""

    def to_internal_value(self, value):
        parsed = parse_datetime(value) if isinstance(value, str) else None
        if parsed is None or parsed.tzinfo is None:
            raise serializers.ValidationError("ISO 8601 date and time with a time zone offset, e.g. "
                                              "2026-10-31T23:59:00+01:00")
        return super().to_internal_value(value)


class CompetitionCreate(serializers.Serializer):
    config_yaml = serializers.CharField(max_length=200_000, trim_whitespace=False)
    registration_deadline = AwareDateTimeField()
    # optional: replace the values of the YAML's ``competition`` section (e.g. from a template)
    id = serializers.CharField(max_length=64, required=False)
    name = serializers.CharField(max_length=200, required=False)
    date = serializers.DateField(required=False)


class InviteCreate(serializers.Serializer):
    club = serializers.CharField(max_length=200)


class EntryCreate(serializers.Serializer):
    club = serializers.CharField(max_length=200)
    first_name = serializers.CharField(max_length=100)
    last_name = serializers.CharField(max_length=100)
    birth_year = serializers.IntegerField(min_value=1900, max_value=2100)
    class_code = serializers.CharField(max_length=32)
    levels = _limited_dict(10, max_length=16)


class LevelsUpdate(serializers.Serializer):
    levels = _limited_dict(10, max_length=16)


class OverrideCreate(serializers.Serializer):
    code = serializers.CharField(max_length=64)
    apparatus = serializers.CharField(max_length=64, required=False, allow_null=True, default=None)
    reason = serializers.CharField(max_length=500)


class JudgeCreate(serializers.Serializer):
    club = serializers.CharField(max_length=200)
    name = serializers.CharField(max_length=200)
    area = serializers.CharField(max_length=8)
    license = serializers.CharField(max_length=200)
    excluded_apparatus = serializers.CharField(max_length=64, required=False, allow_null=True, default=None)


class PanelCreate(serializers.Serializer):
    apparatus = serializers.CharField(max_length=64)
    durchgang = serializers.IntegerField(min_value=1, max_value=20)
    seats = serializers.DictField(child=serializers.ListField(child=serializers.CharField(max_length=8),
                                                              max_length=8))
    mode = serializers.ChoiceField(choices=["devices", "paper"], default="devices")

    def validate_seats(self, value):
        if not 1 <= len(value) <= 6:
            raise serializers.ValidationError("1–6 seats")
        return value


class StartOrder(serializers.Serializer):
    entry_ids = serializers.ListField(child=serializers.CharField(max_length=32), max_length=500)


class PinRequest(serializers.Serializer):
    seat = serializers.CharField(max_length=8, required=False, allow_null=True, default=None)


class EntryRef(serializers.Serializer):
    entry_id = serializers.CharField(max_length=32)


class EMark(serializers.Serializer):
    deduction = serializers.CharField(**POINTS)
    attempt = serializers.IntegerField(min_value=1, max_value=3, default=1)
    key = serializers.CharField(max_length=100, required=False, allow_null=True, default=None)


class PDifficulty(serializers.Serializer):
    level = serializers.CharField(max_length=8)
    wde = serializers.ListField(child=serializers.CharField(**POINTS), max_length=20, default=list)
    attempt = serializers.IntegerField(min_value=1, max_value=3, default=1)


class VaultCode(serializers.Serializer):
    code = serializers.CharField(max_length=16)
    attempt = serializers.IntegerField(min_value=1, max_value=3, default=1)


class PointValue(serializers.Serializer):
    value = serializers.CharField(**POINTS)
    attempt = serializers.IntegerField(min_value=1, max_value=3, default=1)


class PaperEntry(serializers.Serializer):
    e_marks = _limited_dict(4, **POINTS)
    d = serializers.CharField(max_length=12, required=False, allow_null=True, default=None)
    neutral = serializers.CharField(max_length=12, required=False, allow_null=True, default=None)
    attempt = serializers.IntegerField(min_value=1, max_value=3, default=1)


class Correction(serializers.Serializer):
    reason = serializers.CharField(max_length=500)
    attempt = serializers.IntegerField(min_value=1, max_value=3, default=1)
    d = serializers.CharField(max_length=12, required=False, allow_null=True, default=None)
    neutral = serializers.CharField(max_length=12, required=False, allow_null=True, default=None)
    e_marks = _limited_dict(4, {"required": False, "allow_null": True, "default": None}, **POINTS)
