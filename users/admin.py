from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import User

@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Additional Info', {
            'fields': ('phone_number', 'address', 'is_verified')
        }),
    )
    list_display = ['username', 'email', 'phone_number',
                    'is_verified', 'is_staff']
