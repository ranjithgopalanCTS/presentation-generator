from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
import json
import logging

from .models import User, Presentation
from .services import PresentationService

logger = logging.getLogger(__name__)


def home(request):
    """Home page - redirect to dashboard"""
    return redirect('dashboard')


def dashboard(request):
    """Enhanced dashboard with beautification options"""
    
    # For demo purposes, let's get or create a default user
    user, created = User.objects.get_or_create(
        username='demo_user',
        defaults={
            'email': 'demo@example.com',
            'first_name': 'Demo',
            'last_name': 'User'
        }
    )
    if user.monthly_limit != 30:
        user.monthly_limit = 30
        user.save()
        
    if request.method == 'POST':
        # Handle enhanced presentation creation
        if not user.can_create_presentation():
            messages.error(request, 'You have reached your monthly presentation limit!')
            return redirect('dashboard')
        
        # Get basic form data
        title = request.POST.get('title', '').strip()
        prompt = request.POST.get('prompt', '').strip()
        slide_count = request.POST.get('slide_count', '10')
        audience = request.POST.get('audience', 'business')
        
        # Get beautification options
        design_theme = request.POST.get('design_theme', 'clean-minimal')
        layout_style = request.POST.get('layout_style', 'balanced')
        font_style = request.POST.get('font_style', 'modern')
        font_size = request.POST.get('font_size', 'medium')
        
        # Get advanced options
        include_charts = request.POST.get('include_charts') == 'on'
        include_icons = request.POST.get('include_icons') == 'on'
        include_transitions = request.POST.get('include_transitions') == 'on'
        primary_color = request.POST.get('primary_color', '#007bff')
        secondary_color = request.POST.get('secondary_color', '#6c757d')
        animation_level = request.POST.get('animation_level', 'subtle')
        
        # Validate basic input
        if not title or not prompt:
            messages.error(request, 'Title and description are required.')
            return redirect('dashboard')
        
        if len(title) < 3:
            messages.error(request, 'Title must be at least 3 characters long.')
            return redirect('dashboard')
            
        if len(prompt) < 10:
            messages.error(request, 'Description must be at least 10 characters long.')
            return redirect('dashboard')
        
        try:
            slide_count = int(slide_count)
            if slide_count < 5 or slide_count > 50:
                messages.error(request, 'Slide count must be between 5 and 50.')
                return redirect('dashboard')
        except ValueError:
            messages.error(request, 'Invalid slide count.')
            return redirect('dashboard')
        
        # Validate design options
        valid_themes = ['modern-blue', 'elegant-dark', 'vibrant-gradient', 'clean-minimal']
        valid_layouts = ['balanced', 'text-heavy', 'visual-heavy', 'minimal']
        valid_fonts = ['modern', 'classic', 'creative']
        valid_font_sizes = ['small', 'medium', 'large']
        valid_animations = ['none', 'subtle', 'moderate', 'dynamic']
        
        if design_theme not in valid_themes:
            design_theme = 'clean-minimal'
        if layout_style not in valid_layouts:
            layout_style = 'balanced'
        if font_style not in valid_fonts:
            font_style = 'modern'
        if font_size not in valid_font_sizes:
            font_size = 'medium'
        if animation_level not in valid_animations:
            animation_level = 'subtle'
        
        # Validate color hex codes
        def validate_hex_color(color, default):
            if not color or not color.startswith('#') or len(color) != 7:
                return default
            try:
                int(color[1:], 16)
                return color
            except ValueError:
                return default
        
        primary_color = validate_hex_color(primary_color, '#007bff')
        secondary_color = validate_hex_color(secondary_color, '#6c757d')
        
        try:
            # Create presentation with enhanced options
            presentation = Presentation.objects.create(
                user=user,
                title=title,
                prompt=prompt,
                slide_count=slide_count,
                style=design_theme  # Store theme in style field for backward compatibility
            )
            
            # Prepare enhanced form data for service
            enhanced_form_data = {
                'presentation_id': str(presentation.id),
                'title': title,
                'topic': prompt,  # Lambda expects 'topic'
                'slide_count': slide_count,
                'audience': audience,
                'design_theme': design_theme,
                'layout_style': layout_style,
                'font_style': font_style,
                'font_size': font_size,
                'include_charts': include_charts,
                'include_icons': include_icons,
                'include_transitions': include_transitions,
                'primary_color': primary_color,
                'secondary_color': secondary_color,
                'animation_level': animation_level
            }
            
            # Trigger enhanced API call
            service = PresentationService()
            result = service.create_presentation(user, enhanced_form_data)
            
            logger.info(f"Enhanced presentation API called with result: {result}")
            
            if result.get('success'):
                # Update user count
                user.presentations_created += 1
                user.save()
                
                success_message = f'Beautiful presentation "{title}" is being generated with {design_theme} theme! Check back in a few minutes.'
                messages.success(request, success_message)
            else:
                presentation.mark_as_failed('Failed to start generation')
                messages.error(request, 'Failed to start presentation generation. Please try again.')
            
        except Exception as e:
            logger.error(f"Enhanced dashboard creation error: {str(e)}")
            messages.error(request, 'An error occurred while creating your presentation.')
        
        return redirect('dashboard')
    
    # GET request - show enhanced dashboard
    # Get all presentations for stats calculation
    all_presentations = Presentation.objects.filter(user=user).order_by('-created_at')
    
    # Get limited presentations for display
    presentations = all_presentations[:20]
    
    # Calculate stats
    total_presentations = all_presentations.count()
    completed_presentations = all_presentations.filter(status='completed').count()
    processing_presentations = all_presentations.filter(status__in=['pending', 'processing']).count()
    presentations_left = max(0, user.monthly_limit - user.presentations_created)
    
    # Calculate usage percentage
    usage_percentage = 0
    if user.monthly_limit > 0:
        usage_percentage = (user.presentations_created * 100) // user.monthly_limit
    
    context = {
        'user': user,
        'presentations': presentations,
        'presentations_left': presentations_left,
        'total_presentations': total_presentations,
        'completed_presentations': completed_presentations,
        'processing_presentations': processing_presentations,
        'usage_percentage': usage_percentage,
    }
    
    return render(request, 'dashboard.html', context)


def download_presentation(request, presentation_id):
    """Download completed presentation"""
    try:
        presentation = get_object_or_404(
            Presentation,
            id=presentation_id,
            status='completed'
        )
        
        if not presentation.presentation_file:
            messages.error(request, 'Presentation file not available.')
            return redirect('dashboard')
        
        # Increment download count
        presentation.increment_download_count()
        
        # Serve file with enhanced naming
        file_extension = '.pptx'
        theme_suffix = f"_{presentation.style}" if presentation.style != 'business' else ""
        filename = f"{presentation.title}{theme_suffix}{file_extension}"
        
        response = HttpResponse(
            presentation.presentation_file.read(),
            content_type='application/vnd.openxmlformats-officedocument.presentationml.presentation'
        )
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        return response
        
    except Exception as e:
        logger.error(f"Download error: {str(e)}")
        messages.error(request, 'An error occurred while downloading the presentation.')
        return redirect('dashboard')


def presentation_status(request, presentation_id):
    """Get presentation status via AJAX with enhanced information"""
    try:
        presentation = get_object_or_404(Presentation, id=presentation_id)
        
        return JsonResponse({
            'status': presentation.status,
            'title': presentation.title,
            'theme': presentation.style,
            'slide_count': presentation.slide_count,
            'created_at': presentation.created_at.strftime('%Y-%m-%d %H:%M'),
            'download_url': f'/presentations/{presentation_id}/download/' if presentation.status == 'completed' else None,
            'has_enhanced_features': True  # Indicator for frontend
        })
        
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=404)


@csrf_exempt
@require_http_methods(["POST"])
def lambda_callback(request):
    """Handle callbacks from Lambda function with enhanced data"""
    try:
        logger.info("[lambda_callback] Enhanced callback endpoint hit. Raw body: %s", request.body)
        data = json.loads(request.body)
        logger.info("[lambda_callback] Parsed enhanced callback data: %s", data)
        
        presentation_id = data.get('presentation_id')
        if not presentation_id:
            logger.error("[lambda_callback] Missing presentation_id in callback data")
            return JsonResponse({'error': 'Missing presentation_id'}, status=400)
            
        logger.info(f"[lambda_callback] Received enhanced callback for presentation {presentation_id}")
        
        # Process callback using enhanced service
        service = PresentationService()
        success = service.process_claude_callback(data)
        
        if success:
            logger.info(f"[lambda_callback] Enhanced callback processed successfully for {presentation_id}")
            
            # Log enhancement details if available
            design_info = {
                'theme': data.get('design_theme', 'default'),
                'layout': data.get('layout_style', 'default'),
                'font': data.get('font_style', 'default')
            }
            logger.info(f"[lambda_callback] Applied enhancements: {design_info}")
            
            return JsonResponse({
                'status': 'success',
                'enhancements_applied': design_info
            })
        else:
            logger.error(f"[lambda_callback] Enhanced callback processing failed for {presentation_id}")
            return JsonResponse({'error': 'Processing failed'}, status=500)
            
    except json.JSONDecodeError as e:
        logger.error(f"[lambda_callback] Invalid JSON in enhanced callback: {str(e)}")
        return JsonResponse({'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"[lambda_callback] Enhanced callback error: {str(e)}", exc_info=True)
        return JsonResponse({'error': 'Internal server error'}, status=500)


def preview_theme(request):
    """API endpoint to preview theme configurations"""
    if request.method == 'GET':
        theme = request.GET.get('theme', 'clean-minimal')
        
        theme_previews = {
            'modern-blue': {
                'name': 'Modern Blue',
                'description': 'Professional and contemporary with cool blue tones',
                'colors': ['#667eea', '#764ba2', '#ffffff'],
                'best_for': ['Business presentations', 'Technology topics', 'Professional meetings']
            },
            'elegant-dark': {
                'name': 'Elegant Dark',
                'description': 'Sophisticated dark theme with red accents',
                'colors': ['#2c3e50', '#e74c3c', '#ecf0f1'],
                'best_for': ['Executive presentations', 'Luxury brands', 'Evening events']
            },
            'vibrant-gradient': {
                'name': 'Vibrant Gradient',
                'description': 'Energetic and colorful with gradient backgrounds',
                'colors': ['#f093fb', '#f5576c', '#ffffff'],
                'best_for': ['Creative industries', 'Marketing presentations', 'Youth audiences']
            },
            'clean-minimal': {
                'name': 'Clean & Minimal',
                'description': 'Simple and clean design focusing on content',
                'colors': ['#ffffff', '#495057', '#007bff'],
                'best_for': ['Academic presentations', 'Data-heavy content', 'Minimalist approach']
            }
        }
        
        return JsonResponse(theme_previews.get(theme, theme_previews['clean-minimal']))
    
    return JsonResponse({'error': 'Method not allowed'}, status=405)