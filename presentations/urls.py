
# presentations/urls.py
from django.urls import path
from . import views

urlpatterns = [
    # Main pages
    path('', views.dashboard, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    
    # Presentation actions
    path('presentations/<uuid:presentation_id>/download/', views.download_presentation, name='download'),
    path('presentations/<uuid:presentation_id>/status/', views.presentation_status, name='status'),
    
    # API
    path('api/callback/', views.lambda_callback, name='lambda_callback'),
]