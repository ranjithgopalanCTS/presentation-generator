# AI Presentation Generator

A Django-based web application that generates professional PowerPoint presentations using Claude AI. Users can create presentations by simply describing their topic and requirements, and the system will automatically generate slides using AWS Lambda and Claude AI.

## Features

- 🎯 **AI-Powered Generation**: Uses Claude AI to create relevant, professional presentation content
- 🎨 **Multiple Styles**: Choose from Business, Academic, Creative, or Minimal presentation styles
- 📊 **Customizable Slides**: Select number of slides (5-25) based on your needs
- 📈 **Usage Tracking**: Monthly presentation limits with usage analytics
- 🔄 **Real-time Status**: Auto-refresh to track presentation generation progress
- 📱 **Responsive Design**: Modern Bootstrap-based UI that works on all devices
- 🚀 **Serverless Architecture**: AWS Lambda backend for scalable processing

## Project Structure

```
presentation_generator/
├── manage.py
├── requirements.txt
├── README.md
├── .env                          # Environment variables
├── db.sqlite3                    # SQLite database
├── presentation_generator/       # Main Django project
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── presentations/                # Main Django app
│   ├── __init__.py
│   ├── admin.py
│   ├── apps.py
│   ├── models.py                 # User and Presentation models
│   ├── services.py               # AWS Lambda integration
│   ├── views.py                  # Dashboard and API views
│   ├── urls.py                   # URL routing
│   └── migrations/
├── static/                       # Static files
│   └── js/
│       └── dashboard.js          # Frontend JavaScript
└── templates/                    # HTML templates
    ├── base.html                 # Base template with styles
    └── dashboard.html            # Main dashboard interface
```

## Technology Stack

### Backend
- **Django 5.0.1**: Python web framework
- **SQLite**: Database for development
- **AWS Lambda**: Serverless presentation generation
- **AWS S3**: File storage for generated presentations
- **Boto3**: AWS SDK for Python

### Frontend
- **Bootstrap 5.3.2**: CSS framework
- **Font Awesome 6.4.0**: Icons
- **Vanilla JavaScript**: Interactive functionality
- **Google Fonts (Inter)**: Typography

### AI & APIs
- **Claude AI**: Anthropic's language model for content generation
- **python-pptx**: PowerPoint file generation (in Lambda)

## Installation & Setup

### Prerequisites
- Python 3.11+
- Django 5.0+
- AWS Account (for production)
- Claude AI API Key

### 1. Clone Repository
```bash
git clone <repository-url>
cd presentation_generator
```

### 2. Create Virtual Environment
```bash
python -m venv venv
# Windows
venv\Scripts\activate
# macOS/Linux
source venv/bin/activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Environment Configuration
Create a `.env` file in the project root:
```env
DEBUG=True
SECRET_KEY=your-secret-key-here
ALLOWED_HOSTS=localhost,127.0.0.1

# Claude AI Configuration
CLAUDE_API_KEY=your-claude-api-key
CLAUDE_MODEL=claude-3-sonnet-20240229

# AWS Configuration (for production)
AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key
AWS_STORAGE_BUCKET_NAME=your-s3-bucket
AWS_S3_REGION_NAME=us-east-1

# Lambda Configuration
LAMBDA_FUNCTION_NAME=presentation-generator
LAMBDA_REGION=us-east-1
```

### 5. Database Setup
```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser  # Optional
```

### 6. Static Files
```bash
python manage.py collectstatic
```

### 7. Run Development Server
```bash
python manage.py runserver
```

Visit `http://127.0.0.1:8000/` to access the application.

## Usage

### Creating a Presentation

1. **Access Dashboard**: Navigate to the main dashboard
2. **Fill Form**: Enter presentation title and detailed description
3. **Configure Options**: Select number of slides and presentation style
4. **Generate**: Click "Generate Presentation" button
5. **Wait**: Monitor status as AI generates your presentation
6. **Download**: Download the completed PowerPoint file

### Data Flow

When a user clicks "Generate Presentation":

```
User Clicks "Generate Presentation" Button
                    ↓
1. JavaScript Validation (dashboard.js)
                    ↓
2. Form Submission to Django (dashboard.html)
                    ↓
3. Django View Processing (views.py)
                    ↓
4. Database Record Creation (models.py)
                    ↓
5. AWS Lambda Invocation (services.py)
                    ↓
6. Response & Redirect (views.py)
                    ↓
7. User Sees Success Message
```

### Detailed Process

1. **Frontend Validation**: JavaScript validates form fields (title ≥3 chars, description ≥10 chars)
2. **Form Submission**: Data sent to Django backend via POST request
3. **Django Processing**: Views validate data, check user limits, create database record
4. **Database Creation**: New Presentation object created with 'pending' status
5. **Lambda Invocation**: AWS Lambda function called with presentation parameters
6. **Status Update**: Presentation status updated to 'processing'
7. **User Feedback**: Success message displayed, page refreshed to show new presentation

### Background Processing

1. **Lambda Execution**: AWS Lambda receives request and calls Claude AI
2. **AI Generation**: Claude AI generates presentation content based on user prompt
3. **File Creation**: PowerPoint file created using python-pptx library
4. **Storage**: File uploaded to AWS S3 bucket
5. **Callback**: Lambda calls Django callback URL to update status
6. **Completion**: Status updated to 'completed', download link available

## API Endpoints

### Main Views
- `GET /` - Redirects to dashboard
- `GET/POST /dashboard/` - Main dashboard interface
- `GET /presentations/<uuid>/download/` - Download presentation file
- `GET /presentations/<uuid>/status/` - Get presentation status (AJAX)

### API Endpoints
- `POST /api/callback/` - Lambda callback endpoint (CSRF exempt)

## Models

### User Model
```python
class User(AbstractUser):
    presentations_created = IntegerField(default=0)
    monthly_limit = IntegerField(default=10)
    last_reset = DateTimeField(default=timezone.now)
    company = CharField(max_length=100, blank=True)
```

### Presentation Model
```python
class Presentation(models.Model):
    id = UUIDField(primary_key=True, default=uuid.uuid4)
    user = ForeignKey(User, on_delete=CASCADE)
    title = CharField(max_length=200)
    prompt = TextField()
    slide_count = IntegerField(default=10)
    style = CharField(max_length=20, choices=STYLE_CHOICES)
    status = CharField(max_length=20, choices=STATUS_CHOICES)
    presentation_file = FileField(upload_to='presentations/')
    created_at = DateTimeField(auto_now_add=True)
```

## Configuration

### Development Mode
- Uses demo user (no authentication required)
- Mock AWS Lambda calls (returns success without actual processing)
- SQLite database
- Local file storage

### Production Mode
- Proper user authentication
- Real AWS Lambda integration
- PostgreSQL/MySQL database
- S3 file storage
- Environment-based configuration

## Frontend Features

### JavaScript Functionality
- **Real-time Validation**: Form validation with visual feedback
- **Loading States**: Button animations during submission
- **Auto-refresh**: Automatic status updates for processing presentations
- **Character Counter**: Live character count for textarea
- **Error Handling**: Graceful error handling with user notifications

### Responsive Design
- **Mobile-first**: Optimized for mobile devices
- **Bootstrap Grid**: Responsive layout system
- **Modern UI**: Clean, professional interface
- **Accessibility**: Proper ARIA labels and semantic HTML

## Security Features

- **CSRF Protection**: Django CSRF tokens on all forms
- **Input Validation**: Server-side and client-side validation
- **User Limits**: Monthly presentation limits to prevent abuse
- **Error Handling**: Graceful error handling without exposing internals
- **Environment Variables**: Sensitive data stored in environment

## Deployment

### AWS Lambda Setup
1. Create Lambda function with Python runtime
2. Install dependencies: `anthropic`, `python-pptx`, `boto3`
3. Configure environment variables for Claude API
4. Set up S3 bucket for file storage
5. Configure IAM roles and permissions

### Production Deployment
1. Update `ALLOWED_HOSTS` in settings
2. Set `DEBUG=False`
3. Configure production database
4. Set up static file serving
5. Configure domain and SSL

## Development

### Adding New Features
1. Create new views in `views.py`
2. Add URL patterns in `urls.py`
3. Update models if needed
4. Add frontend JavaScript to `dashboard.js`
5. Update templates as required

### Testing
```bash
# Run Django tests
python manage.py test

# Run specific app tests
python manage.py test presentations
```

## Troubleshooting

### Common Issues

1. **Static Files Not Loading**: Run `python manage.py collectstatic`
2. **Database Errors**: Run `python manage.py migrate`
3. **AWS Errors**: Check AWS credentials and permissions
4. **Claude API Errors**: Verify API key and quota limits

### Debug Mode
Enable debug mode in `.env`:
```env
DEBUG=True
```

## Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature-name`
3. Make changes and test thoroughly
4. Commit changes: `git commit -m "Add feature"`
5. Push to branch: `git push origin feature-name`
6. Create Pull Request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Create an issue in the repository
- Check the documentation
- Review the code comments for implementation details

## Changelog

### Version 1.0.0
- Initial release with core functionality
- Django dashboard interface
- AWS Lambda integration
- Claude AI content generation
- Responsive UI design
- User management system

### Connect to SQlite
python manage.py shell

## delete entries
from presentations.models import Presentation
 
# See what you have
processing = Presentation.objects.filter(status='processing')
print(f"Found {processing.count()} processing presentations")
failed = Presentation.objects.filter(status='failed')

print(f"Found {failed.count()} failed presentations")
 
# Show details before deleting
for p in failed:
    print(f"- {p.title} (ID: {p.id}, Created: {p.created_at})")
 
# Delete them permanently
processing_count, details = processing.delete()
deleted_count, details = failed.delete()
print(f"Deleted {deleted_count}  failed presentations! and {processing_count} processing presentations")
print("Done!")
exit()


### reset montly presentation limit 
python manage.py shell 
from presentations.models import User
user = User.objects.get(username='demo_user')  # Change username as needed
user.monthly_limit = 30  # Set to your desired limit
user.save()
print("monthly_limit set to", user.monthly_limit)

### reset created presentation count 

python manage.py shell 
from presentations.models import User
user = User.objects.get(username='demo_user')  # Change username as needed
user.presentations_created = 0  # Set to your desired limit
user.save()
print("monthly_limit set to", user.monthly_limit)