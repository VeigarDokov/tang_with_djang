from django.contrib import admin

from rango.models import ContactMessage


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "datetime_submitted")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("datetime_submitted",)
