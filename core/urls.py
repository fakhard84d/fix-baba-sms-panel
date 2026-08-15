from django.urls import path
from . import views

app_name = 'core'

urlpatterns = [
    path('', views.home_view, name='home'),
    path('access/<str:token>/', views.access_view, name='access'),
    path('submit-request/', views.submit_request_view, name='submit_request'),
    path('upload-photo/', views.upload_photo_ajax, name='upload_photo'),
]
