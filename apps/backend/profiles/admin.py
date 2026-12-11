from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import EmailTemplate, Profile


class EmailTemplateInline(admin.TabularInline):
    model = EmailTemplate
    extra = 0


class CustomUserAdmin(UserAdmin):
    model = Profile
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active", "last_login")
    inlines = [EmailTemplateInline]
    list_filter = ("is_staff", "is_active")
    fieldsets = (
        (None, {"fields": ("email", "password", "confirmed_account", "confirmation_token", "reset_token")}),
        (
            "Personal info",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "company_name",
                    "personal_website",
                    "location",
                    "nationality",
                    "instagram_profile",
                    "facebook_profile",
                    "tiktok_profile",
                    "youtube_profile",
                    "phone",
                    "vat_id",
                    "tax_number",
                )
            },
        ),
        (
            "Permissions",
            {
                "fields": (
                    "is_staff",
                    "is_active",
                    "is_superuser",
                )
            },
        ),
        (
            "Email settings",
            {
                "fields": (
                    "email_host",
                    "email_host_user",
                    "other_email_host",
                    "email_port",
                    "email_host_password",
                    "email_use_tls",
                )
            },
        ),
        (
            "OAuth integrations",
            {
                "fields": (
                    "google_oauth_refresh_token",
                    "google_oauth_access_token",
                    "google_oauth_token_expiry",
                    "outlook_oauth_refresh_token",
                    "outlook_oauth_access_token",
                    "outlook_oauth_token_expiry",
                )
            },
        ),
        (
            "Preferences",
            {
                "fields": (
                    "spoken_languages",
                    "date_format",
                    "table_size",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "password1", "password2", "is_staff", "is_active"),
            },
        ),
    )
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)


admin.site.register(Profile, CustomUserAdmin)
