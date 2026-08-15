import hashlib
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse, HttpResponseForbidden
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from .models import Customer, AccessLink, ServiceRequest


def generate_device_fingerprint(request):
    """تولید اثر انگشت دستگاه بر اساس User-Agent و IP"""
    user_agent = request.META.get('HTTP_USER_AGENT', '')
    ip_address = request.META.get('REMOTE_ADDR', '')
    accept_language = request.META.get('HTTP_ACCEPT_LANGUAGE', '')
    
    fingerprint_string = f"{user_agent}{ip_address}{accept_language}"
    return hashlib.sha256(fingerprint_string.encode()).hexdigest()[:64]


def access_view(request, token):
    """نمای دسترسی از طریق لینک"""
    access_link = get_object_or_404(AccessLink.objects.select_related('customer'), token=token)
    device_fingerprint = generate_device_fingerprint(request)
    
    # بررسی اعتبار لینک
    if not access_link.is_valid():
        return render(request, 'core/link_expired.html', {
            'link': access_link,
            'reason': 'expired_or_invalid'
        })
    
    # استفاده از لینک و ثبت دستگاه
    if not access_link.use_link(device_fingerprint):
        return render(request, 'core/link_expired.html', {
            'link': access_link,
            'reason': 'max_uses_reached'
        })
    
    # ذخیره اطلاعات در سشن برای احراز هویت
    request.session['access_token'] = token
    request.session['customer_id'] = access_link.customer.id
    request.session['device_fingerprint'] = device_fingerprint
    
    # هدایت به صفحه ثبت درخواست
    return redirect('core:submit_request')


def submit_request_view(request):
    """نمای ثبت درخواست سرویس"""
    # بررسی احراز هویت
    access_token = request.session.get('access_token')
    if not access_token:
        return redirect('core:home')
    
    access_link = get_object_or_404(AccessLink.objects.select_related('customer'), token=access_token)
    
    # بررسی مجدد اعتبار
    device_fingerprint = request.session.get('device_fingerprint', generate_device_fingerprint(request))
    if not access_link.can_access(device_fingerprint):
        request.session.flush()
        return render(request, 'core/link_expired.html', {
            'link': access_link,
            'reason': 'access_denied'
        })
    
    customer = access_link.customer
    
    if request.method == 'POST':
        service_type = request.POST.get('service_type')
        description = request.POST.get('description')
        brand = request.POST.get('brand', '')
        model = request.POST.get('model', '')
        purchase_date = request.POST.get('purchase_date') or None
        
        if service_type and description:
            # ایجاد درخواست سرویس
            service_request = ServiceRequest.objects.create(
                access_link=access_link,
                customer=customer,
                service_type=service_type,
                description=description,
                brand=brand,
                model=model,
                purchase_date=purchase_date if purchase_date else None,
                device_fingerprint=device_fingerprint,
                ip_address=request.META.get('REMOTE_ADDR'),
            )
            
            # آپلود عکس‌ها
            photos = request.FILES.getlist('photos')
            for photo in photos:
                service_request.upload_photo(photo, request)
            
            # پاک کردن سشن و نمایش پیام موفقیت
            request.session.flush()
            return render(request, 'core/success.html', {
                'service_request': service_request,
                'customer': customer
            })
    
    return render(request, 'core/submit_request.html', {
        'customer': customer,
        'access_link': access_link,
        'service_types': ServiceRequest.SERVICE_TYPES
    })


def home_view(request):
    """نمای اصلی - راهنما"""
    return render(request, 'core/home.html')


@csrf_exempt
def upload_photo_ajax(request):
    """آپلود عکس با AJAX"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Invalid method'}, status=405)
    
    access_token = request.session.get('access_token')
    if not access_token:
        return JsonResponse({'error': 'Unauthorized'}, status=401)
    
    try:
        access_link = AccessLink.objects.get(token=access_token)
    except AccessLink.DoesNotExist:
        return JsonResponse({'error': 'Invalid link'}, status=404)
    
    photo = request.FILES.get('photo')
    if not photo:
        return JsonResponse({'error': 'No photo provided'}, status=400)
    
    # ایجاد درخواست موقت برای آپلود عکس
    # این فقط برای تست است - در نسخه اصلی باید متفاوت باشد
    return JsonResponse({
        'success': True,
        'url': f'/media/temp/{photo.name}',
        'name': photo.name
    })
