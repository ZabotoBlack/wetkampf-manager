from rest_framework import serializers

from . import models


class LoginSerializer(serializers.Serializer):
    """Either a PIN, or username and password."""

    pin = serializers.CharField(max_length=32, required=False, allow_blank=True)
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)
    password = serializers.CharField(max_length=256, required=False, allow_blank=True, trim_whitespace=False)


class ClubSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Club
        fields = ["id", "name"]


class CompetitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Competition
        fields = ["id", "name", "date", "mode", "active"]


class TeamSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Team
        fields = ["id", "name", "club", "competition"]


class SquadSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Squad
        fields = ["id", "name", "starting_apparatus", "competition"]


class GymnastSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Gymnast
        fields = [
            "id", "name", "gender", "birth_year", "license_number",
            "competition_class", "team", "squad",
        ]


class ScoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Score
        fields = [
            "id", "gymnast", "apparatus", "d_note", "e_note",
            "neutral_deductions", "final_score", "timestamp", "judge",
        ]
        read_only_fields = ["final_score", "timestamp", "judge"]


class RoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Role
        fields = ["id", "name"]


class PermissionSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.Permission
        fields = ["id", "name"]


class UserContextRoleSerializer(serializers.ModelSerializer):
    class Meta:
        model = models.UserContextRole
        fields = ["id", "user", "role", "club", "competition", "apparatus"]
