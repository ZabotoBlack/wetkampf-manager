from django.contrib import admin

from .models import ClubInvite, CompetitionRecord, JournalEntry, StaffProfile


@admin.register(CompetitionRecord)
class CompetitionRecordAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "registration_deadline", "created_at")
    readonly_fields = ("id", "config_yaml", "created_at")


@admin.register(JournalEntry)
class JournalEntryAdmin(admin.ModelAdmin):
    """The journal is the record of truth: read-only."""

    list_display = ("competition", "seq", "at", "command")
    list_filter = ("competition", "command")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "role")


@admin.register(ClubInvite)
class ClubInviteAdmin(admin.ModelAdmin):
    list_display = ("club", "competition", "revoked", "created_at")
    readonly_fields = ("token_hash",)
