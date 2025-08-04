from django.apps import AppConfig

class PresentationsConfig(AppConfig):
    """Configuration for presentations app"""
    
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'presentations'
    verbose_name = 'Presentations'
    
    def ready(self):
        """Import signal handlers when app is ready"""
        try:
            # Import signals if they exist
            from . import signals
        except ImportError:
            pass