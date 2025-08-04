import json
import boto3
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Dict, Any
import anthropic
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN
from pptx.dml.color import RGBColor
import io

# Configure logging
logger = logging.getLogger()
logger.setLevel(logging.INFO)

class PresentationGenerator:
    def __init__(self):
        self.claude_client = anthropic.Anthropic(
            api_key=os.environ['CLAUDE_API_KEY']
        )
        self.s3_client = boto3.client('s3')
        self.bucket_name = os.environ['S3_BUCKET_NAME']
        
        # Presentation styles
        self.styles = {
            'business': {
                'primary_color': RGBColor(31, 78, 121),
                'secondary_color': RGBColor(59, 130, 246),
                'background_color': RGBColor(255, 255, 255),
                'text_color': RGBColor(31, 41, 55),
                'font_name': 'Calibri'
            },
            'academic': {
                'primary_color': RGBColor(55, 65, 81),
                'secondary_color': RGBColor(5, 150, 105),
                'background_color': RGBColor(249, 250, 251),
                'text_color': RGBColor(17, 24, 39),
                'font_name': 'Times New Roman'
            },
            'creative': {
                'primary_color': RGBColor(124, 58, 237),
                'secondary_color': RGBColor(245, 158, 11),
                'background_color': RGBColor(255, 255, 255),
                'text_color': RGBColor(55, 65, 81),
                'font_name': 'Arial'
            },
            'minimal': {
                'primary_color': RGBColor(0, 0, 0),
                'secondary_color': RGBColor(107, 114, 128),
                'background_color': RGBColor(255, 255, 255),
                'text_color': RGBColor(17, 24, 39),
                'font_name': 'Helvetica'
            }
        }
    
    def generate_content(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        prompt = f'''
        Create a professional presentation on: "{request_data['topic']}"
        
        Requirements:
        - Title: {request_data['title']}
        - Number of slides: {request_data['slide_count']}
        - Style: {request_data['style']}
        - Target audience: General audience
        
        Return a JSON structure with:
        {{
            "title": "Main presentation title",
            "slides": [
                {{
                    "slide_number": 1,
                    "type": "title",
                    "title": "Slide title",
                    "content": "Main content text",
                    "bullet_points": ["Point 1", "Point 2", "Point 3"],
                    "speaker_notes": "Notes for presenter"
                }}
            ]
        }}
        
        Make content engaging and appropriate for the topic.
        Return ONLY the JSON structure.
        '''
        
        try:
            response = self.claude_client.messages.create(
                model=request_data.get('claude_model', 'claude-3-sonnet-20240229'),
                max_tokens=4000,
                temperature=0.7,
                messages=[{"role": "user", "content": prompt}]
            )
            
            content = response.content[0].text
            
            # Extract JSON from response
            import re
            json_match = re.search(r'\\{[\\s\\S]*\\}', content)
            if json_match:
                presentation_data = json.loads(json_match.group())
                return {'success': True, 'data': presentation_data}
            else:
                # Fallback: try to parse entire response
                presentation_data = json.loads(content)
                return {'success': True, 'data': presentation_data}
                
        except Exception as e:
            logger.error(f"Content generation error: {str(e)}")
            return {'success': False, 'error': str(e)}
    
    def create_powerpoint(self, presentation_data: Dict[str, Any], style: str) -> io.BytesIO:
        prs = Presentation()
        style_config = self.styles.get(style, self.styles['business'])
        
        # Remove default slide
        xml_slides = prs.slides._sldIdLst
        xml_slides.remove(xml_slides[0])
        
        for slide_data in presentation_data['slides']:
            slide_type = slide_data.get('type', 'content')
            
            if slide_type == 'title':
                slide_layout = prs.slide_layouts[0]
            else:
                slide_layout = prs.slide_layouts[1]
            
            slide = prs.slides.add_slide(slide_layout)
            
            # Set title
            if slide.shapes.title:
                title = slide.shapes.title
                title.text = slide_data['title']
                title.text_frame.paragraphs[0].font.color.rgb = style_config['primary_color']
                title.text_frame.paragraphs[0].font.name = style_config['font_name']
                title.text_frame.paragraphs[0].font.size = Pt(32)
                title.text_frame.paragraphs[0].font.bold = True
            
            # Add content
            if slide_type != 'title' and len(slide.placeholders) > 1:
                content_placeholder = slide.placeholders[1]
                
                if slide_data.get('bullet_points'):
                    text_frame = content_placeholder.text_frame
                    text_frame.clear()
                    
                    for i, bullet in enumerate(slide_data['bullet_points']):
                        p = text_frame.paragraphs[0] if i == 0 else text_frame.add_paragraph()
                        p.text = bullet
                        p.level = 0
                        p.font.color.rgb = style_config['text_color']
                        p.font.name = style_config['font_name']
                        p.font.size = Pt(18)
                else:
                    content_placeholder.text = slide_data.get('content', '')
                    for paragraph in content_placeholder.text_frame.paragraphs:
                        paragraph.font.color.rgb = style_config['text_color']
                        paragraph.font.name = style_config['font_name']
                        paragraph.font.size = Pt(16)
            
            # Add speaker notes
            if slide_data.get('speaker_notes'):
                notes_slide = slide.notes_slide
                notes_slide.notes_text_frame.text = slide_data['speaker_notes']
        
        # Save to BytesIO
        ppt_buffer = io.BytesIO()
        prs.save(ppt_buffer)
        ppt_buffer.seek(0)
        return ppt_buffer
    
    def upload_to_s3(self, file_buffer: io.BytesIO, file_key: str) -> str:
        try:
            self.s3_client.upload_fileobj(
                file_buffer,
                self.bucket_name,
                file_key,
                ExtraArgs={
                    'ContentType': 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
                    'ContentDisposition': 'attachment'
                }
            )
            
            # Generate presigned URL (valid for 7 days)
            url = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': file_key},
                ExpiresIn=604800
            )
            return url
        except Exception as e:
            logger.error(f"S3 upload error: {str(e)}")
            raise
    
    def send_callback(self, presentation_id: str, status: str, data: Dict[str, Any] = None):
        callback_url = os.environ.get('CALLBACK_URL')
        if not callback_url:
            return
        
        callback_data = {
            'presentation_id': presentation_id,
            'status': status,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
        if data:
            callback_data.update(data)
        
        try:
            import requests
            response = requests.post(callback_url, json=callback_data, timeout=30)
            response.raise_for_status()
            logger.info(f"Callback sent for {presentation_id}")
        except Exception as e:
            logger.error(f"Callback failed: {str(e)}")
    
    def process_presentation(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        presentation_id = request_data['presentation_id']
        
        try:
            logger.info(f"Generating content for {presentation_id}")
            
            # Generate content
            content_result = self.generate_content(request_data)
            if not content_result['success']:
                raise Exception(content_result['error'])
            
            presentation_data = content_result['data']
            
            # Create PowerPoint
            logger.info(f"Creating PowerPoint for {presentation_id}")
            ppt_buffer = self.create_powerpoint(presentation_data, request_data['style'])
            
            # Upload to S3
            file_key = f"presentations/{presentation_id}/{request_data['title']}.pptx"
            file_url = self.upload_to_s3(ppt_buffer, file_key)
            
            # Send success callback
            self.send_callback(presentation_id, 'completed', {
                'file_url': file_url,
                'content': presentation_data
            })
            
            logger.info(f"Presentation {presentation_id} completed")
            return {'success': True, 'file_url': file_url}
            
        except Exception as e:
            error_message = str(e)
            logger.error(f"Error processing {presentation_id}: {error_message}")
            
            # Send failure callback
            self.send_callback(presentation_id, 'failed', {'error': error_message})
            return {'success': False, 'error': error_message}

def lambda_handler(event, context):
    logger.info(f"Lambda invocation: {json.dumps(event)}")
    
    try:
        if not event.get('presentation_id'):
            raise ValueError("presentation_id is required")
        
        generator = PresentationGenerator()
        result = generator.process_presentation(event)
        
        return {
            'statusCode': 200,
            'body': json.dumps(result)
        }
        
    except Exception as e:
        logger.error(f"Lambda error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'success': False, 'error': str(e)})
        }