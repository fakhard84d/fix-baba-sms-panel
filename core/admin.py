from django.contrib import admin
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from .models import Customer, AccessLink, ServiceRequest


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('first_name', 'last_name', 'phone_number', 'created_at', 'is_active')
    list_filter = ('is_active', 'created_at')
    search_fields = ('first_name', 'last_name', 'phone_number')
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (_('اطلاعات شخصی'), {
            'fields': ('first_name', 'last_name', 'phone_number')
        }),
        (_('وضعیت'), {
            'fields': ('is_active', 'created_at')
        }),
    )


@admin.register(AccessLink)
class AccessLinkAdmin(admin.ModelAdmin):
    list_display = ('customer', 'token', 'current_uses', 'max_uses', 'expires_at', 'is_active', 'is_valid_status')
    list_filter = ('is_active', 'expires_at', 'created_at')
    search_fields = ('customer__phone_number', 'customer__first_name', 'customer__last_name', 'token')
    readonly_fields = ('token', 'created_at', 'authorized_devices')
    
    def is_valid_status(self, obj):
        if obj.is_valid():
            return format_html('<span style="color: green;">✓ معتبر</span>')
        return format_html('<span style="color: red;">✗ نامعتبر</span>')
    
    is_valid_status.short_description = _('وضعیت اعتبار')


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = ('customer', 'service_type', 'status', 'brand', 'created_at', 'has_photos')
    list_filter = ('status', 'service_type', 'created_at')
    search_fields = ('customer__phone_number', 'customer__first_name', 'description')
    readonly_fields = ('access_link', 'customer', 'device_fingerprint', 'ip_address', 'created_at', 'updated_at', 'photos_display')
    
    def has_photos(self, obj):
        count = len(obj.photos) if obj.photos else 0
        if count > 0:
            return format_html('<span style="color: green;">{} عکس</span>', count)
        return format_html('<span style="color: gray;">بدون عکس</span>')
    
    has_photos.short_description = _('عکس‌ها')
    
    def photos_display(self, obj):
        if not obj.photos:
            return _('بدون عکس')
        html = '<div style="display: flex; flex-wrap: wrap; gap: 10px;">'
        for photo in obj.photos:
            html += f'<a href="{photo["url"]}" target="_blank"><img src="{photo["url"]}" style="width: 150px; height: 150px; object-fit: cover; border-radius: 8px;"></a>'
        html += '</div>'
        return format_html(html)
    
    photos_display.short_description = _('گالری عکس‌ها')
