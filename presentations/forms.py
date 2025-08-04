from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.core.exceptions import ValidationError
from .models import User, Presentation

class UserRegistrationForm(UserCreationForm):
    """Custom user registration form"""
    
    first_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'First Name'
        })
    )
    
    last_name = forms.CharField(
        max_length=30,
        required=True,
        widget=forms.TextInput(attrs={
            'class': 'form-control', 
            'placeholder': 'Last Name'
        })
    )
    
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={
            'class': 'form-control',
            'placeholder': 'Email Address'
        })
    )
    
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')
        widgets = {
            'username': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Username'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        
        # Update password field widgets
        self.fields['password1'].widget = forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password'
        })
        self.fields['password2'].widget = forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Confirm Password'
        })
        
        # Update help texts
        self.fields['password1'].help_text = 'Password must be at least 8 characters long'
        self.fields['password2'].help_text = 'Enter the same password as before, for verification'
        self.fields['username'].help_text = 'Username must be unique and at least 3 characters long'
    
    def clean_email(self):
        email = self.cleaned_data.get('email')
        if User.objects.filter(email=email).exists():
            raise ValidationError('A user with this email already exists.')
        return email
    
    def clean_username(self):
        username = self.cleaned_data.get('username')
        if len(username) < 3:
            raise ValidationError('Username must be at least 3 characters long.')
        return username

class UserLoginForm(forms.Form):
    """Custom login form"""
    
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Username',
            'autofocus': True
        })
    )
    
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={
            'class': 'form-control',
            'placeholder': 'Password'
        })
    )

class PresentationCreateForm(forms.ModelForm):
    """Form for creating presentations"""
    
    class Meta:
        model = Presentation
        fields = ['title', 'prompt', 'slide_count', 'style']
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g., AI in Healthcare',
                'maxlength': '200'
            }),
            'prompt': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Describe your presentation topic in detail. Include your target audience, key points to cover, and any specific requirements...',
                'minlength': '10'
            }),
            'slide_count': forms.Select(attrs={
                'class': 'form-select'
            }),
            'style': forms.Select(attrs={
                'class': 'form-select'
            })
        }
    
    def __init__(self, *args, **kwargs):
        self.user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        # Add help texts
        self.fields['title'].help_text = 'Give your presentation a clear, descriptive title'
        self.fields['prompt'].help_text = 'Be specific about your topic, audience, and key points to cover'
        self.fields['slide_count'].help_text = 'Choose the number of slides you want'
        self.fields['style'].help_text = 'Select the visual style for your presentation'
    
    def clean_title(self):
        title = self.cleaned_data.get('title', '').strip()
        if len(title) < 3:
            raise ValidationError('Title must be at least 3 characters long.')
        return title
    
    def clean_prompt(self):
        prompt = self.cleaned_data.get('prompt', '').strip()
        if len(prompt) < 10:
            raise ValidationError('Prompt must be at least 10 characters long.')
        return prompt
    
    def clean(self):
        cleaned_data = super().clean()
        
        # Check user limits
        if self.user and not self.user.can_create_presentation():
            raise ValidationError(
                'You have reached your monthly presentation limit. '
                'Please wait for the monthly reset or upgrade your plan.'
            )
        
        return cleaned_data

class PresentationFilterForm(forms.Form):
    """Form for filtering presentations"""
    
    STATUS_CHOICES = [('', 'All Statuses')] + Presentation.STATUS_CHOICES
    STYLE_CHOICES = [('', 'All Styles')] + Presentation.STYLE_CHOICES
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search presentations...'
        })
    )
    
    status = forms.ChoiceField(
        choices=STATUS_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )
    
    style = forms.ChoiceField(
        choices=STYLE_CHOICES,
        required=False,
        widget=forms.Select(attrs={'class': 'form-select'})
    )