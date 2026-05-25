from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from import_export.admin import ImportExportModelAdmin
from simple_history.admin import SimpleHistoryAdmin

from . import models


@admin.register(models.User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("PIN-Anmeldung", {"fields": ("pin",)}),
    )
    list_display = ("username", "email", "pin", "is_staff", "is_active")


@admin.register(models.Club)
class ClubAdmin(ImportExportModelAdmin):
    list_display = ("name",)
    search_fields = ("name",)


@admin.register(models.Competition)
class CompetitionAdmin(ImportExportModelAdmin):
    list_display = ("name", "date", "mode", "active")
    list_filter = ("mode", "active")


@admin.register(models.Team)
class TeamAdmin(ImportExportModelAdmin):
    list_display = ("name", "club", "competition")
    list_filter = ("competition", "club")
    search_fields = ("name",)


@admin.register(models.Squad)
class SquadAdmin(admin.ModelAdmin):
    list_display = ("name", "starting_apparatus", "competition")
    list_filter = ("competition",)


@admin.register(models.Gymnast)
class GymnastAdmin(ImportExportModelAdmin):
    list_display = (
        "name", "gender", "team", "competition_class", "squad",
    )
    list_filter = ("gender", "team__competition", "competition_class")
    search_fields = ("name", "license_number")
    list_select_related = ("team", "squad")


@admin.register(models.Score)
class ScoreAdmin(SimpleHistoryAdmin):
    list_display = (
        "gymnast", "apparatus", "d_note", "e_note",
        "neutral_deductions", "final_score", "judge", "timestamp",
    )
    list_filter = ("apparatus", "gymnast__team__competition")
    readonly_fields = ("final_score", "timestamp")


admin.site.register(models.Role)
admin.site.register(models.Permission)
admin.site.register(models.UserContextRole)
