from django.core.management.base import BaseCommand
from core.models import Customer, AccessLink
from datetime import timedelta
from django.utils import timezone


class Command(BaseCommand):
    help = 'ایجاد لینک دسترسی برای مشتریان'

    def add_arguments(self, parser):
        parser.add_argument('phone_number', type=str, help='شماره تلفن مشتری')
        parser.add_argument('--first_name', type=str, default='', help='نام مشتری')
        parser.add_argument('--last_name', type=str, default='', help='نام خانوادگی مشتری')
        parser.add_argument('--expires_days', type=int, default=7, help='تعداد روزهای اعتبار لینک')
        parser.add_argument('--create_customer', action='store_true', help='ایجاد مشتری جدید در صورت عدم وجود')

    def handle(self, *args, **options):
        phone_number = options['phone_number']
        first_name = options['first_name']
        last_name = options['last_name']
        expires_days = options['expires_days']
        create_customer = options['create_customer']

        # جستجوی مشتری
        try:
            customer = Customer.objects.get(phone_number=phone_number)
            self.stdout.write(self.style.SUCCESS(f'مشتری یافت شد: {customer}'))
        except Customer.DoesNotExist:
            if create_customer:
                if not first_name or not last_name:
                    self.stdout.write(self.style.ERROR('برای ایجاد مشتری جدید، نام و نام خانوادگی الزامی است.'))
                    return
                customer = Customer.objects.create(
                    phone_number=phone_number,
                    first_name=first_name,
                    last_name=last_name
                )
                self.stdout.write(self.style.SUCCESS(f'مشتری جدید ایجاد شد: {customer}'))
            else:
                self.stdout.write(self.style.ERROR(f'مشتری با شماره {phone_number} یافت نشد. از --create_customer استفاده کنید.'))
                return

        # ایجاد لینک دسترسی
        access_link = AccessLink.create_for_customer(customer, expires_days=expires_days)
        
        # ساخت لینک کامل
        from django.conf import settings
        base_url = settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else 'localhost:8000'
        if not base_url.startswith('http'):
            base_url = f'http://{base_url}'
        
        full_url = f'{base_url}/access/{access_link.token}/'
        
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write(self.style.SUCCESS('لینک دسترسی با موفقیت ایجاد شد'))
        self.stdout.write(self.style.SUCCESS('=' * 60))
        self.stdout.write(f'مشتری: {customer.first_name} {customer.last_name}')
        self.stdout.write(f'شماره تلفن: {customer.phone_number}')
        self.stdout.write(f'توکن: {access_link.token}')
        self.stdout.write(f'حداکثر استفاده: {access_link.max_uses} بار')
        self.stdout.write(f'تاریخ انقضا: {access_link.expires_at.strftime("%Y/%m/%d %H:%M")}')
        self.stdout.write(self.style.SUCCESS('-' * 60))
        self.stdout.write(self.style.SUCCESS('لینک کامل:'))
        self.stdout.write(self.style.WARNING(full_url))
        self.stdout.write(self.style.SUCCESS('=' * 60))
        
        # پیامک نمونه
        sms_template = f"""
سلام {customer.first_name} {customer.last_name} عزیز
لینک درخواست سرویس شما:
{full_url}
این لینک ۵ بار قابل استفاده است و تا تاریخ {expires_days} روز آینده معتبر است.
خدمات پس از فروش
"""
        self.stdout.write(self.style.SUCCESS('متن پیامک پیشنهادی:'))
        self.stdout.write(sms_template)
