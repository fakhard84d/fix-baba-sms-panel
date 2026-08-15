import uuid
import hashlib
from django.db import models
from django.utils import timezone
from django.conf import settings


class Customer(models.Model):
    """مدل مشتری - اطلاعات مشتریان قدیمی"""
    phone_number = models.CharField(max_length=11, unique=True, verbose_name='شماره تلفن')
    first_name = models.CharField(max_length=50, verbose_name='نام')
    last_name = models.CharField(max_length=50, verbose_name='نام خانوادگی')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ایجاد')
    is_active = models.BooleanField(default=True, verbose_name='فعال')

    class Meta:
        verbose_name = 'مشتری'
        verbose_name_plural = 'مشتریان'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.phone_number}"

    def generate_access_token(self):
        """تولید توکن دسترسی امن برای لینک"""
        timestamp = timezone.now().isoformat()
        unique_string = f"{self.phone_number}{timestamp}{uuid.uuid4()}"
        return hashlib.sha256(unique_string.encode()).hexdigest()[:32]


class AccessLink(models.Model):
    """مدل لینک دسترسی - لینک‌های یکبار مصرف با محدودیت 5 بار استفاده"""
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='access_links', verbose_name='مشتری')
    token = models.CharField(max_length=32, unique=True, verbose_name='توکن دسترسی')
    max_uses = models.PositiveSmallIntegerField(default=5, verbose_name='حداکثر تعداد استفاده')
    current_uses = models.PositiveSmallIntegerField(default=0, verbose_name='تعداد استفاده فعلی')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ایجاد')
    expires_at = models.DateTimeField(verbose_name='تاریخ انقضا')
    is_active = models.BooleanField(default=True, verbose_name='فعال')
    
    # ذخیره دستگاه‌هایی که قبلاً لاگین کرده‌اند
    authorized_devices = models.JSONField(default=list, blank=True, verbose_name='دستگاه‌های مجاز')

    class Meta:
        verbose_name = 'لینک دسترسی'
        verbose_name_plural = 'لینک‌های دسترسی'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['token']),
            models.Index(fields=['expires_at']),
        ]

    def __str__(self):
        return f"لینک {self.customer} - {self.current_uses}/{self.max_uses}"

    def is_valid(self):
        """بررسی اعتبار لینک"""
        if not self.is_active:
            return False
        if timezone.now() > self.expires_at:
            return False
        if self.current_uses >= self.max_uses:
            return False
        return True

    def can_access(self, device_fingerprint):
        """
        بررسی امکان دسترسی
        اگر دستگاه قبلاً مجاز شده باشد، همیشه می‌تواند دسترسی داشته باشد
        در غیر این صورت، فقط اگر تعداد استفاده‌ها کمتر از حد مجاز باشد
        """
        if not self.is_valid():
            return False
        
        # اگر دستگاه قبلاً مجاز شده باشد
        if device_fingerprint in self.authorized_devices:
            return True
        
        # اگر دستگاه جدید است و هنوز ظرفیت وجود دارد
        return self.current_uses < self.max_uses

    def use_link(self, device_fingerprint):
        """
        استفاده از لینک و ثبت دستگاه
        بازگشت True در صورت موفقیت، False در صورت عدم موفقیت
        """
        if not self.can_access(device_fingerprint):
            return False
        
        # اگر دستگاه قبلاً مجاز نشده باشد، آن را اضافه کن و تعداد استفاده را افزایش بده
        if device_fingerprint not in self.authorized_devices:
            self.authorized_devices.append(device_fingerprint)
            self.current_uses += 1
            self.save(update_fields=['authorized_devices', 'current_uses'])
        else:
            # دستگاه قبلاً مجاز شده، فقط ذخیره کن که دسترسی داشته
            self.save(update_fields=[])
        
        return True

    @classmethod
    def create_for_customer(cls, customer, expires_days=7):
        """ایجاد لینک دسترسی جدید برای مشتری"""
        from datetime import timedelta
        
        token = customer.generate_access_token()
        expires_at = timezone.now() + timedelta(days=expires_days)
        
        return cls.objects.create(
            customer=customer,
            token=token,
            expires_at=expires_at
        )


class ServiceRequest(models.Model):
    """مدل درخواست سرویس - ثبت درخواست‌های مشتریان"""
    SERVICE_TYPES = [
        ('oven', 'اجاق گاز'),
        ('hood', 'هود'),
        ('fridge', 'یخچال'),
        ('freezer', 'فریزر'),
        ('washer', 'ماشین لباسشویی'),
        ('dishwasher', 'ماشین ظرفشویی'),
        ('package', 'پکیج'),
        ('ac', 'کولر'),
        ('water_heater', 'آبگرمکن'),
        ('other', 'سایر'),
    ]

    STATUS_CHOICES = [
        ('pending', 'در انتظار بررسی'),
        ('reviewed', 'بررسی شده'),
        ('in_progress', 'در حال انجام'),
        ('completed', 'انجام شده'),
        ('cancelled', 'لغو شده'),
    ]

    access_link = models.ForeignKey(AccessLink, on_delete=models.CASCADE, related_name='service_requests', verbose_name='لینک دسترسی')
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='service_requests', verbose_name='مشتری')
    
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPES, verbose_name='نوع سرویس')
    description = models.TextField(verbose_name='توضیحات مشکل')
    brand = models.CharField(max_length=100, blank=True, verbose_name='برند دستگاه')
    model = models.CharField(max_length=100, blank=True, verbose_name='مدل دستگاه')
    purchase_date = models.DateField(null=True, blank=True, verbose_name='تاریخ خرید')
    
    photos = models.JSONField(default=list, blank=True, verbose_name='عکس‌ها')
    
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending', verbose_name='وضعیت')
    admin_notes = models.TextField(blank=True, verbose_name='یادداشت‌های ادمین')
    
    device_fingerprint = models.CharField(max_length=64, verbose_name='اثر انگشت دستگاه')
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='آدرس IP')
    
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='تاریخ ثبت')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='تاریخ به‌روزرسانی')

    class Meta:
        verbose_name = 'درخواست سرویس'
        verbose_name_plural = 'درخواست‌های سرویس'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['service_type']),
            models.Index(fields=['created_at']),
        ]

    def __str__(self):
        return f"درخواست {self.get_service_type_display()} - {self.customer}"

    def upload_photo(self, file, request=None):
        """آپلود عکس برای درخواست"""
        import os
        from django.core.files.storage import default_storage
        from django.utils.text import get_valid_filename
        
        if not file:
            return None
        
        # تولید نام فایل یکتا
        filename = f"{uuid.uuid4()}_{get_valid_filename(file.name)}"
        filepath = f"requests/{filename}"
        
        # ذخیره فایل
        saved_path = default_storage.save(filepath, file)
        file_url = default_storage.url(saved_path)
        
        # اضافه کردن به لیست عکس‌ها
        self.photos.append({
            'url': file_url,
            'original_name': file.name,
            'uploaded_at': timezone.now().isoformat()
        })
        self.save(update_fields=['photos'])
        
        return file_url
