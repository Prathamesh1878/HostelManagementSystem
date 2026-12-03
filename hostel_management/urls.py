from django.contrib import admin
from django.urls import path, include
from hostel import views

urlpatterns = [

    path('admin/', admin.site.urls),

    path('test-email/', views.test_email, name='test_email'),

    path('', include('hostel.urls')),

]