from django.contrib import admin

from rango.models import ContactMessage, PokusajSlanja, PostavkeObrasca


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "datetime_submitted")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("datetime_submitted",)


@admin.register(PostavkeObrasca)
class PostavkeObrascaAdmin(admin.ModelAdmin):
    list_display = ("__str__", "promijenio", "promijenjeno")
    readonly_fields = ("promijenio", "promijenjeno", "upozorenje_poslano")


@admin.register(PokusajSlanja)
class PokusajSlanjaAdmin(admin.ModelAdmin):
    list_display = ("vrijeme", "ishod", "razlog", "ip_sazetak")
    list_filter = ("ishod", "razlog")
    readonly_fields = ("vrijeme", "ishod", "razlog", "ip_sazetak")
