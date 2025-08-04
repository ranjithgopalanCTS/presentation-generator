from django.db import models
from django.contrib.auth.models import AbstractUser
import uuid
import json
from django.utils import timezone


class User(AbstractUser):
    """Enhanced User model with presentation limits and preferences"""
    # Keep existing fields from original model
    first_name = models.CharField(max_length=30)
    last_name = models.CharField(max_length=30)
    email = models.EmailField(unique=True)
    
    # Subscription tracking (keep existing logic)
    presentations_created = models.IntegerField(default=0)
    monthly_limit = models.IntegerField(default=30)
    last_reset = models.DateTimeField(default=timezone.now)
    
    # Profile
    company = models.CharField(max_length=100, blank=True)
    
    # NEW: Enhanced user preferences for design
    preferred_theme = models.CharField(
        max_length=50, 
        default='clean-minimal',
        choices=[
            ('modern-blue', 'Modern Blue'),
            ('elegant-dark', 'Elegant Dark'), 
            ('vibrant-gradient', 'Vibrant Gradient'),
            ('clean-minimal', 'Clean & Minimal'),
        ]
    )
    preferred_layout = models.CharField(
        max_length=50,
        default='balanced',
        choices=[
            ('balanced', 'Balanced'),
            ('text-heavy', 'Text Heavy'),
            ('visual-heavy', 'Visual Heavy'),
            ('minimal', 'Minimal'),
        ]
    ) 
    preferred_font = models.CharField(
        max_length=50,
        default='modern',
        choices=[
            ('modern', 'Modern Sans'),
            ('classic', 'Classic Serif'),
            ('creative', 'Creative Fun'),
        ]
    )
    
    # NEW: User analytics
    total_downloads = models.IntegerField(default=0)
    last_activity = models.DateTimeField(auto_now=True)
    
    def can_create_presentation(self):
        """Check if user can create another presentation (keep existing logic)"""
        # Reset monthly counter if needed (simple monthly reset)
        now = timezone.now()
        if (now - self.last_reset).days >= 30:
            self.presentations_created = 0
            self.last_reset = now
            self.save()
        
        return self.presentations_created < self.monthly_limit
    
    def get_usage_percentage(self):
        """Get usage percentage for progress bars"""
        if self.monthly_limit == 0:
            return 0
        return min(100, (self.presentations_created * 100) // self.monthly_limit)
    
    def reset_monthly_count(self):
        """Reset monthly presentation count (called by cron job)"""
        self.presentations_created = 0
        self.save()
    
    def get_preferred_design_options(self):
        """Get user's preferred design options as dict"""
        return {
            'design_theme': self.preferred_theme,
            'layout_style': self.preferred_layout,
            'font_style': self.preferred_font,
            'font_size': 'medium',  # Default
            'include_charts': True,  # Default
            'include_icons': True,   # Default
            'include_transitions': False,  # Default
            'animation_level': 'subtle'  # Default
        }
    
    def __str__(self):
        return f"{self.username} ({self.email})"


class Presentation(models.Model):
    """Enhanced Presentation model with design options and analytics"""
    
    # Keep existing status choices with same values
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]
    
    # Keep existing style choices for backward compatibility
    STYLE_CHOICES = [
        ('business', 'Business'),
        ('academic', 'Academic'),
        ('creative', 'Creative'),
        ('minimal', 'Minimal'),
    ]
    
    # NEW: Enhanced design choices
    THEME_CHOICES = [
        ('modern-blue', 'Modern Blue'),
        ('elegant-dark', 'Elegant Dark'),
        ('vibrant-gradient', 'Vibrant Gradient'),
        ('clean-minimal', 'Clean & Minimal'),
    ]
    
    LAYOUT_CHOICES = [
        ('balanced', 'Balanced'),
        ('text-heavy', 'Text Heavy'),
        ('visual-heavy', 'Visual Heavy'),
        ('minimal', 'Minimal'),
    ]
    
    FONT_CHOICES = [
        ('modern', 'Modern Sans'),
        ('classic', 'Classic Serif'),
        ('creative', 'Creative Fun'),
    ]
    
    AUDIENCE_CHOICES = [
        ('business', 'Business Professionals'),
        ('academic', 'Academics & Researchers'),
        ('students', 'Students'),
        ('executives', 'C-Level Executives'),
        ('technical', 'Technical Teams'),
        ('general', 'General Audience'),
    ]
    
    # Keep all existing primary fields exactly as they were
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='presentations')
    
    # Keep existing user input fields
    title = models.CharField(max_length=200)
    prompt = models.TextField(help_text="Describe your presentation topic and requirements")
    slide_count = models.IntegerField(default=10)
    style = models.CharField(max_length=20, choices=STYLE_CHOICES, default='business')  # Keep for backward compatibility
    
    # Keep existing system fields
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    lambda_request_id = models.CharField(max_length=100, blank=True)  # Keep existing field name
    error_message = models.TextField(blank=True)
    
    # Keep existing generated content fields
    presentation_file = models.FileField(upload_to='presentations/', blank=True, null=True)
    generated_content = models.JSONField(blank=True, null=True)
    
    # Keep existing timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    
    # Keep existing analytics
    download_count = models.IntegerField(default=0)
    
    # NEW: Enhanced design options (added fields)
    audience = models.CharField(max_length=50, choices=AUDIENCE_CHOICES, default='business')
    design_theme = models.CharField(max_length=50, choices=THEME_CHOICES, default='clean-minimal')
    layout_style = models.CharField(max_length=50, choices=LAYOUT_CHOICES, default='balanced')
    font_style = models.CharField(max_length=50, choices=FONT_CHOICES, default='modern')
    font_size = models.CharField(
        max_length=20,
        choices=[('small', 'Small'), ('medium', 'Medium'), ('large', 'Large')],
        default='medium'
    )
    
    # NEW: Visual enhancements
    include_charts = models.BooleanField(default=True)
    include_icons = models.BooleanField(default=True)
    include_transitions = models.BooleanField(default=False)
    
    # NEW: Color customization
    primary_color = models.CharField(max_length=7, default='#007bff')  # Hex color
    secondary_color = models.CharField(max_length=7, default='#6c757d')  # Hex color
    
    # NEW: Animation settings
    animation_level = models.CharField(
        max_length=20,
        choices=[
            ('none', 'None'),
            ('subtle', 'Subtle'),
            ('moderate', 'Moderate'),
            ('dynamic', 'Dynamic')
        ],
        default='subtle'
    )
    
    # NEW: Additional metadata and analytics
    processing_time = models.FloatField(blank=True, null=True)  # Time in seconds
    file_size = models.IntegerField(blank=True, null=True)  # Size in bytes
    generation_metadata = models.JSONField(default=dict, blank=True)  # Store additional metadata
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['created_at']),
            models.Index(fields=['design_theme']),
        ]
    
    def __str__(self):
        return f"{self.title} - {self.user.username}"
    
    # Keep all existing methods with same signatures
    def mark_as_processing(self, request_id):
        """Mark presentation as processing"""
        self.status = 'processing'
        self.lambda_request_id = request_id
        self.save()
    
    def mark_as_completed(self, file_path=None):
        """Mark presentation as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        if file_path:
            self.presentation_file = file_path
        # NEW: Calculate processing time
        if self.created_at:
            self.processing_time = (self.completed_at - self.created_at).total_seconds()
        self.error_message = ""  # Clear any previous errors
        self.save()
    
    def mark_as_failed(self, error_message):
        """Mark presentation as failed"""
        self.status = 'failed'
        self.error_message = error_message
        self.save()
    
    def increment_download_count(self):
        """Increment download count and update user stats"""
        self.download_count += 1
        self.user.total_downloads += 1
        self.save(update_fields=['download_count'])
        self.user.save(update_fields=['total_downloads'])
    
    # NEW: Additional helper methods
    def get_design_summary(self):
        """Get a summary of design options used"""
        return {
            'theme': self.get_design_theme_display(),
            'layout': self.get_layout_style_display(),
            'font': self.get_font_style_display(),
            'audience': self.get_audience_display(),
            'features': self.get_enabled_features()
        }
    
    def get_enabled_features(self):
        """Get list of enabled design features"""
        features = []
        if self.include_charts:
            features.append('Charts & Graphs')
        if self.include_icons:
            features.append('Icons')
        if self.include_transitions:
            features.append('Transitions')
        if self.animation_level != 'none':
            features.append(f'{self.get_animation_level_display()} Animations')
        return features
    
    def get_file_size_display(self):
        """Get human-readable file size"""
        if not self.file_size:
            return 'Unknown'
        
        size = self.file_size
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} TB"
    
    def get_processing_time_display(self):
        """Get human-readable processing time"""
        if not self.processing_time:
            return 'Unknown'
        
        time = self.processing_time
        if time < 60:
            return f"{time:.1f} seconds"
        elif time < 3600:
            return f"{time/60:.1f} minutes"
        else:
            return f"{time/3600:.1f} hours"
    
    def update_file_metadata(self):
        """Update file size and other metadata after file save"""
        if self.presentation_file:
            try:
                self.file_size = self.presentation_file.size
                self.save(update_fields=['file_size'])
            except:
                pass
    
    def get_design_options_dict(self):
        """Get all design options as a dictionary for API calls"""
        return {
            'design_theme': self.design_theme,
            'layout_style': self.layout_style,
            'font_style': self.font_style,
            'font_size': self.font_size,
            'audience': self.audience,
            'include_charts': self.include_charts,
            'include_icons': self.include_icons,
            'include_transitions': self.include_transitions,
            'primary_color': self.primary_color,
            'secondary_color': self.secondary_color,
            'animation_level': self.animation_level
        }