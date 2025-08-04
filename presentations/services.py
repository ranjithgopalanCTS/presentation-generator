import json
import boto3
import logging
from typing import Dict, Any, List
from django.conf import settings
from django.core.files.base import ContentFile
from .models import Presentation
import requests
import io
import re

# Only import pptx if available
try:
    from pptx import Presentation as PPTXPresentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
    from pptx.chart.data import CategoryChartData
    from pptx.oxml.xmlchemy import OxmlElement
    PPTX_AVAILABLE = True
except ImportError:
    PPTX_AVAILABLE = False
    logging.warning("python-pptx not installed. PPT generation will be disabled.")

logger = logging.getLogger(__name__)

class PresentationService:
    """Enhanced service for handling presentation generation with beautification options"""
    
    def __init__(self):
        self.api_url = getattr(settings, 'EXTERNAL_API_URL', None)
        self.api_name = self._extract_api_name(self.api_url)
        if not self.api_url:
            logger.warning("External API URL not configured - API integration disabled")

    def _extract_api_name(self, url):
        if not url:
            return 'unknown_api'
        try:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            return parsed.netloc or url
        except Exception:
            return url

    def create_presentation(self, user, form_data: Dict[str, Any]) -> Dict[str, Any]:
        """Create presentation with enhanced design options"""
        presentation_id = form_data['presentation_id']
        logger.info(f"presentation id: {presentation_id}")
        
        # Enhanced payload with design options
        payload = {
            'presentation_id': presentation_id,
            'user_id': str(user.id),
            'title': form_data['title'],
            'topic': form_data['topic'],
            'slide_count': form_data['slide_count'],
            'audience': form_data.get('audience', 'business'),
            'design_theme': form_data.get('design_theme', 'clean-minimal'),
            'layout_style': form_data.get('layout_style', 'balanced'),
            'font_style': form_data.get('font_style', 'modern'),
            'font_size': form_data.get('font_size', 'medium'),
            'include_charts': form_data.get('include_charts', True),
            'include_icons': form_data.get('include_icons', True),
            'include_transitions': form_data.get('include_transitions', False),
            'primary_color': form_data.get('primary_color', '#007bff'),
            'secondary_color': form_data.get('secondary_color', '#6c757d'),
            'animation_level': form_data.get('animation_level', 'subtle'),
            'claude_model': getattr(settings, 'CLAUDE_MODEL', None),
        }
        
        logger.info(f"[{self.api_name}] Service call initiated with enhanced options.")
        logger.info(f"[{self.api_name}] Request payload: {json.dumps(payload)}")
        
        try:
            response = requests.post(self.api_url, json=payload, timeout=30)
            logger.info(f"[{self.api_name}] Service call completed. Status code: {response.status_code}")
            logger.info(f"[{self.api_name}] Response body: {response.text}")
            response.raise_for_status()

            response_data = response.json()
            if "body" in response_data and isinstance(response_data["body"], str):
                inner_data = json.loads(response_data["body"])
            else:
                inner_data = response_data

            request_id = inner_data.get('presentation_id', '')
            status = inner_data.get('status', '')
            content = inner_data.get('content')
            error = inner_data.get('error')

            presentation = Presentation.objects.get(id=presentation_id)
            if status == 'completed' and content:
                presentation.generated_content = json.dumps(content) if isinstance(content, dict) else content
                if PPTX_AVAILABLE:
                    slides_content = self._parse_claude_content(content)
                    logger.info(f"Generated slides content: {slides_content}")
                    pptx_buffer = self._create_enhanced_powerpoint(slides_content, form_data)
                    file_name = f"{form_data['title']}_{presentation_id}.pptx"
                    presentation.presentation_file.save(
                        file_name,
                        ContentFile(pptx_buffer.getvalue()),
                        save=True
                    )
                presentation.mark_as_completed()
                presentation.save()
                logger.info(f"[{self.api_name}] Presentation {presentation_id} marked as completed.")
                return {'success': True, 'request_id': request_id}
            else:
                presentation.mark_as_failed(error or "Claude API failed")
                logger.error(f"[{self.api_name}] Presentation {presentation_id} failed: {error}")
                return {'success': False, 'error': error}
                
        except Exception as e:
            logger.error(f"[{self.api_name}] Service call failed: {str(e)}", exc_info=True)
            try:
                presentation = Presentation.objects.get(id=presentation_id)
                presentation.mark_as_failed(f"API invocation failed: {str(e)}")
            except Exception as ex:
                logger.error(f"[{self.api_name}] Failed to mark presentation as failed: {str(ex)}", exc_info=True)
            return {'success': False, 'error': str(e)}

    def _parse_claude_content(self, content: str) -> dict:
        """Enhanced parsing with better structure detection"""
        # If content is already a dict with slides, return it directly
        if isinstance(content, dict) and 'slides' in content:
            return content
        
        import re
        slides = []
        
        # Ensure content is a string
        if isinstance(content, dict):
            content = content.get('content', str(content))
        
        # Try multiple patterns for slide detection
        patterns = [
            r'(?:^|\n)##\s*Slide\s*\d+[:\-]?\s*(.+?)(?=\n##|\n#|\Z)',
            r'(?:^|\n)#\s*(.+?)(?=\n#|\Z)',
            r'(?:^|\n)\d+\.\s*(.+?)(?=\n\d+\.|\Z)'
        ]
        
        slide_sections = None
        for pattern in patterns:
            matches = re.findall(pattern, content, re.DOTALL | re.MULTILINE)
            if matches and len(matches) > 1:
                slide_sections = matches
                break
        
        if not slide_sections:
            # Fallback: split by double newlines
            slide_sections = [s.strip() for s in content.split('\n\n') if s.strip()]
        
        for idx, section in enumerate(slide_sections):
            lines = section.split('\n')
            title = lines[0].strip('#* -').strip() if lines else f"Slide {idx+1}"
            
            # Extract bullet points and content
            bullets = []
            content_text = ""
            
            for line in lines[1:]:
                line = line.strip()
                if line.startswith(('*', '-', '•')):
                    bullets.append(line.strip('*- •').strip())
                elif line:
                    content_text += line + "\n"
            
            slides.append({
                'title': title,
                'content': content_text.strip(),
                'bullets': bullets,
                'slide_type': 'title' if idx == 0 else 'content'
            })
        
        return {'slides': slides}

    def _analyze_content_for_visuals(self, slide_data: dict) -> dict:
        """Analyze slide content to determine what visuals to create"""
        title = slide_data.get('title', '').lower()
        content = slide_data.get('content', '').lower()
        bullets = ' '.join(slide_data.get('bullets', [])).lower()
        all_text = f"{title} {content} {bullets}"
        
        visual_suggestions = {
            'chart_type': None,
            'chart_data': None,
            'icons': [],
            'infographic_type': None
        }
        
        # Detect chart opportunities
        if any(keyword in all_text for keyword in ['timeline', 'gantt', 'schedule', 'milestone', 'phase']):
            visual_suggestions['chart_type'] = 'timeline'
            visual_suggestions['chart_data'] = self._extract_timeline_data(slide_data)
            
        elif any(keyword in all_text for keyword in ['percentage', '%', 'growth', 'increase', 'decrease', 'comparison']):
            visual_suggestions['chart_type'] = 'bar_chart'
            visual_suggestions['chart_data'] = self._extract_percentage_data(slide_data)
            
        elif any(keyword in all_text for keyword in ['process', 'workflow', 'step', 'approach', 'methodology']):
            visual_suggestions['chart_type'] = 'process_flow'
            visual_suggestions['chart_data'] = self._extract_process_steps(slide_data)
            
        elif any(keyword in all_text for keyword in ['resource', 'team', 'composition', 'allocation']):
            visual_suggestions['chart_type'] = 'pie_chart'
            visual_suggestions['chart_data'] = self._extract_resource_data(slide_data)
            
        elif any(keyword in all_text for keyword in ['architecture', 'environment', 'infrastructure']):
            visual_suggestions['infographic_type'] = 'architecture'
            
        # Detect icon opportunities
        icon_keywords = {
            'cloud': '☁️', 'aws': '☁️', 'database': '🗄️', 'security': '🔒',
            'migration': '➡️', 'data': '📊', 'analytics': '📈', 'team': '👥',
            'process': '⚙️', 'timeline': '📅', 'risk': '⚠️', 'success': '✅',
            'strategy': '🎯', 'performance': '📊', 'cost': '💰', 'efficiency': '⚡'
        }
        
        for keyword, icon in icon_keywords.items():
            if keyword in all_text:
                visual_suggestions['icons'].append(icon)
        
        return visual_suggestions

    def _extract_timeline_data(self, slide_data: dict) -> dict:
        """Extract timeline/milestone data from content"""
        bullets = slide_data.get('bullets', [])
        timeline_data = []
        
        for bullet in bullets:
            # Look for week/month patterns
            week_match = re.search(r'week\s*(\d+)', bullet.lower())
            month_match = re.search(r'month\s*(\d+)', bullet.lower())
            
            if week_match:
                timeline_data.append({
                    'period': f"Week {week_match.group(1)}",
                    'task': bullet.split(':', 1)[-1].strip() if ':' in bullet else bullet
                })
            elif month_match:
                timeline_data.append({
                    'period': f"Month {month_match.group(1)}",
                    'task': bullet.split(':', 1)[-1].strip() if ':' in bullet else bullet
                })
                
        return {'timeline_items': timeline_data}

    def _extract_percentage_data(self, slide_data: dict) -> dict:
        """Extract percentage/numeric data for charts"""
        content_text = f"{slide_data.get('content', '')} {' '.join(slide_data.get('bullets', []))}"
        
        # Look for percentages
        percentages = re.findall(r'(\d+)%', content_text)
        numbers_with_context = re.findall(r'(\d+(?:\.\d+)?)\s*(tb|gb|mb|weeks?|months?|people?|users?)', content_text.lower())
        
        chart_data = []
        if percentages:
            chart_data.append({'category': 'Improvement', 'value': int(percentages[0]) if percentages else 30})
            chart_data.append({'category': 'Current', 'value': 100 - int(percentages[0]) if percentages else 70})
            
        if numbers_with_context:
            for num, unit in numbers_with_context[:4]:  # Limit to 4 data points
                chart_data.append({'category': f"Data ({unit})", 'value': float(num)})
                
        return {'data_points': chart_data}

    def _extract_process_steps(self, slide_data: dict) -> dict:
        """Extract process steps for flow charts"""
        bullets = slide_data.get('bullets', [])
        steps = []
        
        for i, bullet in enumerate(bullets[:6]):  # Limit to 6 steps
            # Clean up bullet text
            step_text = bullet.strip('*- •').strip()
            if ':' in step_text:
                step_text = step_text.split(':', 1)[0]
            steps.append({'step': i+1, 'description': step_text[:50]})  # Limit length
            
        return {'process_steps': steps}

    def _extract_resource_data(self, slide_data: dict) -> dict:
        """Extract resource allocation data for pie charts"""
        bullets = slide_data.get('bullets', [])
        resources = []
        
        for bullet in bullets:
            # Look for numbers followed by role/resource
            match = re.search(r'(\d+)\s+([a-zA-Z\s]+)', bullet)
            if match:
                count, role = match.groups()
                resources.append({'resource': role.strip(), 'count': int(count)})
                
        return {'resource_allocation': resources}

    def _create_enhanced_powerpoint(self, content_data: Dict[str, Any], form_data: Dict[str, Any]) -> io.BytesIO:
        """Create enhanced PowerPoint with real charts and visuals"""
        if not PPTX_AVAILABLE:
            raise Exception("python-pptx not available")
        
        prs = PPTXPresentation()
        
        # Remove default slide if exists
        if len(prs.slides) > 0:
            slide_id = prs.slides._sldIdLst[0]
            prs.part.drop_rel(slide_id.rId)
            del prs.slides._sldIdLst[0]
        
        # Get enhanced theme configuration
        theme_config = self._get_theme_config(form_data)
        
        for idx, slide_data in enumerate(content_data['slides']):
            if slide_data['slide_type'] == 'title':
                slide = self._create_title_slide(prs, slide_data, theme_config, form_data)
            else:
                # Analyze content for visual opportunities
                visual_suggestions = self._analyze_content_for_visuals(slide_data)
                slide = self._create_enhanced_content_slide(prs, slide_data, theme_config, form_data, idx, visual_suggestions)
        
        # Apply global theme settings
        self._apply_global_theme(prs, theme_config)
        
        # Save to BytesIO buffer
        pptx_buffer = io.BytesIO()
        prs.save(pptx_buffer)
        pptx_buffer.seek(0)
        return pptx_buffer

    def _create_enhanced_content_slide(self, prs, slide_data, theme_config, form_data, slide_index, visual_suggestions):
        """Create content slide with real charts and visuals"""
        layout_style = theme_config['layout_style']
        
        # Choose layout based on visual needs
        if visual_suggestions['chart_type'] or layout_style == 'visual-heavy':
            slide_layout = prs.slide_layouts[5]  # Blank layout for custom design
        else:
            slide_layout = prs.slide_layouts[1]  # Title and content
        
        slide = prs.slides.add_slide(slide_layout)
        
        # Set background
        if theme_config['design_theme'] != 'clean-minimal':
            self._set_slide_background(slide, theme_config)
        
        # Add title
        title_left = Inches(0.5)
        title_top = Inches(0.2)
        title_width = Inches(9)
        title_height = Inches(1)
        
        title_box = slide.shapes.add_textbox(title_left, title_top, title_width, title_height)
        title_frame = title_box.text_frame
        title_p = title_frame.paragraphs[0]
        title_p.text = slide_data['title']
        title_p.font.name = theme_config['fonts']['title']
        title_p.font.size = Pt(theme_config['font_sizes']['title'])
        title_p.font.color.rgb = theme_config['colors']['primary']
        title_p.font.bold = True
        
        # Create visuals based on analysis
        if visual_suggestions['chart_type'] and theme_config['include_charts']:
            self._add_smart_chart(slide, visual_suggestions, theme_config)
            # Add text content on the side
            self._add_text_content_with_chart(slide, slide_data, theme_config)
        else:
            # Add regular content
            self._add_enhanced_text_content(slide, slide_data, theme_config, visual_suggestions)
        
        # Add decorative elements
        if theme_config['design_theme'] in ['modern-blue', 'vibrant-gradient']:
            self._add_decorative_elements(slide, theme_config, slide_index)
        
        return slide

    def _add_smart_chart(self, slide, visual_suggestions, theme_config):
        """Add appropriate chart based on content analysis"""
        chart_type = visual_suggestions['chart_type']
        chart_data = visual_suggestions['chart_data']
        
        # Chart dimensions
        chart_left = Inches(5.5)
        chart_top = Inches(1.5)
        chart_width = Inches(4)
        chart_height = Inches(4.5)
        
        try:
            if chart_type == 'bar_chart' and chart_data and chart_data.get('data_points'):
                self._create_bar_chart(slide, chart_left, chart_top, chart_width, chart_height, 
                                     chart_data['data_points'], theme_config)
                                     
            elif chart_type == 'pie_chart' and chart_data and chart_data.get('resource_allocation'):
                self._create_pie_chart(slide, chart_left, chart_top, chart_width, chart_height,
                                     chart_data['resource_allocation'], theme_config)
                                     
            elif chart_type == 'timeline' and chart_data and chart_data.get('timeline_items'):
                self._create_timeline_visual(slide, chart_left, chart_top, chart_width, chart_height,
                                           chart_data['timeline_items'], theme_config)
                                           
            elif chart_type == 'process_flow' and chart_data and chart_data.get('process_steps'):
                self._create_process_flow(slide, chart_left, chart_top, chart_width, chart_height,
                                        chart_data['process_steps'], theme_config)
            else:
                # Fallback to placeholder with relevant icon
                self._create_visual_placeholder(slide, chart_left, chart_top, chart_width, chart_height, 
                                              chart_type, theme_config)
                                              
        except Exception as e:
            logger.warning(f"Failed to create chart: {e}")
            self._create_visual_placeholder(slide, chart_left, chart_top, chart_width, chart_height, 
                                          'generic', theme_config)

    def _create_bar_chart(self, slide, left, top, width, height, data_points, theme_config):
        """Create a real bar chart"""
        chart_data = CategoryChartData()
        chart_data.categories = [item['category'] for item in data_points[:5]]  # Limit to 5 categories
        chart_data.add_series('Values', [item['value'] for item in data_points[:5]])
        
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED, left, top, width, height, chart_data
        ).chart
        
        # Style the chart
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        
        # Color the series
        series = chart.series[0]
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = theme_config['colors']['primary']

    def _create_pie_chart(self, slide, left, top, width, height, resource_data, theme_config):
        """Create a real pie chart"""
        chart_data = CategoryChartData()
        chart_data.categories = [item['resource'] for item in resource_data[:6]]
        chart_data.add_series('Count', [item['count'] for item in resource_data[:6]])
        
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.PIE, left, top, width, height, chart_data
        ).chart
        
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.RIGHT

    def _create_timeline_visual(self, slide, left, top, width, height, timeline_items, theme_config):
        """Create a timeline visualization"""
        # Create timeline as connected shapes
        item_count = len(timeline_items)
        if item_count == 0:
            return
            
        step_width = width / max(item_count, 1)
        
        for i, item in enumerate(timeline_items[:6]):  # Limit to 6 items
            # Timeline box
            box_left = left + (i * step_width)
            box_top = top + height * 0.3
            box_width = step_width * 0.8
            box_height = height * 0.4
            
            # Create timeline box
            timeline_box = slide.shapes.add_shape(
                MSO_SHAPE.RECTANGLE, box_left, box_top, box_width, box_height
            )
            timeline_box.fill.solid()
            timeline_box.fill.fore_color.rgb = theme_config['colors']['primary']
            timeline_box.line.color.rgb = theme_config['colors']['secondary']
            
            # Add text
            text_frame = timeline_box.text_frame
            text_frame.clear()
            p = text_frame.paragraphs[0]
            p.text = f"{item['period']}\n{item['task'][:30]}"
            p.font.size = Pt(10)
            p.font.color.rgb = RGBColor(255, 255, 255)
            p.alignment = PP_ALIGN.CENTER
            
            # Connect with arrow (except last item)
            if i < item_count - 1:
                arrow_left = box_left + box_width
                arrow_top = box_top + box_height / 2
                arrow_width = step_width * 0.2
                arrow_height = Pt(20)
                
                arrow = slide.shapes.add_shape(
                    MSO_SHAPE.RIGHT_ARROW, arrow_left, arrow_top - arrow_height/2, 
                    arrow_width, arrow_height
                )
                arrow.fill.solid()
                arrow.fill.fore_color.rgb = theme_config['colors']['secondary']
                arrow.line.fill.background()

    def _create_process_flow(self, slide, left, top, width, height, process_steps, theme_config):
        """Create a process flow diagram"""
        step_count = len(process_steps)
        if step_count == 0:
            return
            
        if step_count <= 3:
            # Horizontal flow
            step_width = width / step_count
            for i, step in enumerate(process_steps):
                step_left = left + (i * step_width)
                step_top = top + height * 0.2
                step_w = step_width * 0.8
                step_h = height * 0.6
                
                self._create_process_step(slide, step_left, step_top, step_w, step_h, 
                                        step, theme_config, i < step_count - 1)
        else:
            # Grid layout for more steps
            cols = 2
            rows = (step_count + 1) // 2
            step_width = width / cols
            step_height = height / rows
            
            for i, step in enumerate(process_steps[:6]):  # Limit to 6
                col = i % cols
                row = i // cols
                step_left = left + (col * step_width)
                step_top = top + (row * step_height)
                
                self._create_process_step(slide, step_left, step_top, 
                                        step_width * 0.8, step_height * 0.8,
                                        step, theme_config, False)

    def _create_process_step(self, slide, left, top, width, height, step, theme_config, add_arrow):
        """Create individual process step"""
        # Step box
        step_box = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height
        )
        step_box.fill.solid()
        step_box.fill.fore_color.rgb = theme_config['colors']['primary']
        step_box.line.color.rgb = theme_config['colors']['secondary']
        
        # Add text
        text_frame = step_box.text_frame
        text_frame.clear()
        p = text_frame.paragraphs[0]
        p.text = f"{step['step']}. {step['description']}"
        p.font.size = Pt(12)
        p.font.color.rgb = RGBColor(255, 255, 255)
        p.alignment = PP_ALIGN.CENTER
        
        # Add arrow if needed
        if add_arrow:
            arrow_left = left + width
            arrow_top = top + height / 2 - Pt(10)
            arrow_width = Inches(0.5)
            arrow_height = Pt(20)
            
            arrow = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW, arrow_left, arrow_top, arrow_width, arrow_height
            )
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = theme_config['colors']['secondary']

    def _create_visual_placeholder(self, slide, left, top, width, height, chart_type, theme_config):
        """Create visual placeholder when real chart creation fails"""
        placeholder = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, left, top, width, height
        )
        placeholder.fill.solid()
        placeholder.fill.fore_color.rgb = theme_config['colors']['accent']
        placeholder.line.color.rgb = theme_config['colors']['primary']
        
        # Add placeholder text with relevant icon
        icons = {
            'bar_chart': '📊',
            'pie_chart': '🥧',
            'timeline': '📅', 
            'process_flow': '⚙️',
            'architecture': '🏗️',
            'generic': '📈'
        }
        
        icon = icons.get(chart_type, '📊')
        text_frame = placeholder.text_frame
        text_frame.clear()
        p = text_frame.paragraphs[0]
        p.text = f"{icon}\n{chart_type.replace('_', ' ').title()}\nVisualization"
        p.font.size = Pt(16)
        p.font.color.rgb = theme_config['colors']['secondary']
        p.alignment = PP_ALIGN.CENTER

    def _add_text_content_with_chart(self, slide, slide_data, theme_config):
        """Add text content when chart is present"""
        # Text area (left side)
        text_left = Inches(0.5)
        text_top = Inches(1.5)
        text_width = Inches(4.5)
        text_height = Inches(5)
        
        textbox = slide.shapes.add_textbox(text_left, text_top, text_width, text_height)
        text_frame = textbox.text_frame
        text_frame.word_wrap = True
        
        # Add content
        if slide_data.get('content'):
            p = text_frame.paragraphs[0]
            p.text = slide_data['content'][:300]  # Limit content when chart is present
            p.font.name = theme_config['fonts']['body']
            p.font.size = Pt(theme_config['font_sizes']['body'])
            p.font.color.rgb = theme_config['colors']['text']
        
        # Add key bullets
        for bullet in slide_data.get('bullets', [])[:4]:  # Limit bullets
            p = text_frame.add_paragraph()
            p.text = f"• {bullet}"
            p.font.name = theme_config['fonts']['body']
            p.font.size = Pt(theme_config['font_sizes']['body'] - 2)
            p.font.color.rgb = theme_config['colors']['text']
            p.space_after = Pt(6)

    def _add_enhanced_text_content(self, slide, slide_data, theme_config, visual_suggestions):
        """Add enhanced text content with icons"""
        # Full text area
        text_left = Inches(0.5)
        text_top = Inches(1.5)
        text_width = Inches(9)  
        text_height = Inches(5.5)
        
        textbox = slide.shapes.add_textbox(text_left, text_top, text_width, text_height)
        text_frame = textbox.text_frame
        text_frame.word_wrap = True
        
        # Add content with icons if available
        if slide_data.get('content'):
            p = text_frame.paragraphs[0]
            icons_text = ' '.join(visual_suggestions.get('icons', [])[:3])  # Limit to 3 icons
            p.text = f"{icons_text} {slide_data['content']}" if icons_text else slide_data['content']
            p.font.name = theme_config['fonts']['body']
            p.font.size = Pt(theme_config['font_sizes']['body'])
            p.font.color.rgb = theme_config['colors']['text']
        
        # Add bullets with spacing
        for bullet in slide_data.get('bullets', []):
            p = text_frame.add_paragraph()
            p.text = f"• {bullet}"
            p.font.name = theme_config['fonts']['body']
            p.font.size = Pt(theme_config['font_sizes']['body'])
            p.font.color.rgb = theme_config['colors']['text']
            p.space_after = Pt(8)

    # Keep all existing methods (_get_theme_config, _create_title_slide, etc.)
    def _get_theme_config(self, form_data: Dict[str, Any]) -> dict:
        """Get comprehensive theme configuration"""
        design_theme = form_data.get('design_theme', 'clean-minimal')
        layout_style = form_data.get('layout_style', 'balanced')
        font_style = form_data.get('font_style', 'modern')
        font_size = form_data.get('font_size', 'medium')
        
        # Theme color schemes
        theme_colors = {
            'modern-blue': {
                'primary': RGBColor(102, 126, 234),
                'secondary': RGBColor(118, 75, 162),
                'accent': RGBColor(255, 255, 255),
                'text': RGBColor(33, 37, 41),
                'background': RGBColor(248, 249, 250)
            },
            'elegant-dark': {
                'primary': RGBColor(44, 62, 80),
                'secondary': RGBColor(231, 76, 60),
                'accent': RGBColor(236, 240, 241),
                'text': RGBColor(255, 255, 255),
                'background': RGBColor(52, 73, 94)
            },
            'vibrant-gradient': {
                'primary': RGBColor(240, 147, 251),
                'secondary': RGBColor(245, 87, 108),
                'accent': RGBColor(255, 255, 255),
                'text': RGBColor(33, 37, 41),
                'background': RGBColor(255, 248, 250)
            },
            'clean-minimal': {
                'primary': RGBColor(0, 123, 255),
                'secondary': RGBColor(108, 117, 125),
                'accent': RGBColor(255, 255, 255),
                'text': RGBColor(33, 37, 41),
                'background': RGBColor(255, 255, 255)
            }
        }
        
        # Font configurations
        font_configs = {
            'modern': {
                'title': 'Segoe UI',
                'body': 'Segoe UI',
                'accent': 'Segoe UI Semibold'
            },
            'classic': {
                'title': 'Times New Roman',
                'body': 'Times New Roman',
                'accent': 'Times New Roman Bold'
            },
            'creative': {
                'title': 'Comic Sans MS',
                'body': 'Comic Sans MS',
                'accent': 'Comic Sans MS Bold'
            }
        }
        
        # Font sizes
        font_sizes = {
            'small': {'title': 32, 'subtitle': 20, 'body': 16, 'caption': 12},
            'medium': {'title': 40, 'subtitle': 24, 'body': 18, 'caption': 14},
            'large': {'title': 48, 'subtitle': 28, 'body': 22, 'caption': 16}
        }
        
        # Custom colors if provided
        colors = theme_colors.get(design_theme, theme_colors['clean-minimal'])
        if form_data.get('primary_color'):
            try:
                hex_color = form_data['primary_color'].lstrip('#')
                rgb = tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))
                colors['primary'] = RGBColor(*rgb)
            except:
                pass
        
        return {
            'colors': colors,
            'fonts': font_configs.get(font_style, font_configs['modern']),
            'font_sizes': font_sizes.get(font_size, font_sizes['medium']),
            'layout_style': layout_style,
            'design_theme': design_theme,
            'include_charts': form_data.get('include_charts', True),
            'include_icons': form_data.get('include_icons', True),
            'animation_level': form_data.get('animation_level', 'subtle')
        }

    def _create_title_slide(self, prs, slide_data, theme_config, form_data):
        """Create enhanced title slide"""
        slide_layout = prs.slide_layouts[0]
        slide = prs.slides.add_slide(slide_layout)
        
        # Set background color based on theme
        if theme_config['design_theme'] != 'clean-minimal':
            self._set_slide_background(slide, theme_config)
        
        # Configure title
        if slide.shapes.title:
            title = slide.shapes.title
            title.text = slide_data['title']
            
            # Enhanced title formatting
            title_paragraph = title.text_frame.paragraphs[0]
            title_paragraph.font.name = theme_config['fonts']['title']
            title_paragraph.font.size = Pt(theme_config['font_sizes']['title'])
            title_paragraph.font.color.rgb = theme_config['colors']['text']
            title_paragraph.font.bold = True
            title_paragraph.alignment = PP_ALIGN.CENTER
        
        # Configure subtitle
        if len(slide.placeholders) > 1:
            subtitle = slide.placeholders[1]
            subtitle.text = slide_data['content']
            
            subtitle_paragraph = subtitle.text_frame.paragraphs[0]
            subtitle_paragraph.font.name = theme_config['fonts']['body']
            subtitle_paragraph.font.size = Pt(theme_config['font_sizes']['subtitle'])
            subtitle_paragraph.font.color.rgb = theme_config['colors']['secondary']
            subtitle_paragraph.alignment = PP_ALIGN.CENTER
        
        return slide

    def _add_decorative_elements(self, slide, theme_config, slide_index):
        """Add decorative elements based on theme"""
        if theme_config['design_theme'] == 'modern-blue':
            # Add subtle geometric shapes
            shape = slide.shapes.add_shape(
                MSO_SHAPE.CIRCLE,
                Inches(8.5), Inches(0.2), Inches(1), Inches(1)
            )
            shape.fill.solid()
            shape.fill.fore_color.rgb = theme_config['colors']['primary']
            shape.fill.transparency = 0.7
            shape.line.fill.background()
        
        elif theme_config['design_theme'] == 'vibrant-gradient':
            # Add colorful accent shapes
            for i in range(3):
                shape = slide.shapes.add_shape(
                    MSO_SHAPE.RECTANGLE,
                    Inches(0.1 + i * 0.3), Inches(6.8), Inches(0.2), Inches(0.8)
                )
                shape.fill.solid()
                colors = [theme_config['colors']['primary'], theme_config['colors']['secondary'], theme_config['colors']['accent']]
                shape.fill.fore_color.rgb = colors[i % len(colors)]
                shape.line.fill.background()

    def _set_slide_background(self, slide, theme_config):
        """Set slide background based on theme"""
        try:
            background = slide.background
            fill = background.fill
            fill.solid()
            fill.fore_color.rgb = theme_config['colors']['background']
        except:
            # Fallback if background setting fails
            pass

    def _apply_global_theme(self, prs, theme_config):
        """Apply global theme settings to presentation"""
        try:
            # Set slide size if needed
            prs.slide_width = Inches(10)
            prs.slide_height = Inches(7.5)
        except:
            pass

    def process_claude_callback(self, callback_data: dict) -> bool:
        """Process callback from Lambda with enhanced content"""
        try:
            logger.info(f"[process_claude_callback] Callback data: {callback_data}")
            presentation_id = callback_data.get('presentation_id')
            if not presentation_id:
                logger.error("[process_claude_callback] Callback missing presentation_id")
                return False
                
            presentation = Presentation.objects.get(id=presentation_id)
            logger.info(f"[process_claude_callback] Fetched presentation: {presentation}")
            
            if callback_data.get('status') == 'completed':
                content_data = callback_data.get('content', {})
                logger.info(f"[process_claude_callback] Content data: {content_data}")
                
                if content_data and isinstance(content_data, dict) and content_data.get('slides') and PPTX_AVAILABLE:
                    # Get enhanced form data from presentation or callback
                    form_data = {
                        'title': presentation.title,
                        'topic': presentation.prompt,
                        'design_theme': callback_data.get('design_theme', 'clean-minimal'),
                        'layout_style': callback_data.get('layout_style', 'balanced'),
                        'font_style': callback_data.get('font_style', 'modern'),
                        'font_size': callback_data.get('font_size', 'medium'),
                        'include_charts': callback_data.get('include_charts', True),
                        'include_icons': callback_data.get('include_icons', True),
                        'primary_color': callback_data.get('primary_color', '#007bff'),
                        'secondary_color': callback_data.get('secondary_color', '#6c757d'),
                        'animation_level': callback_data.get('animation_level', 'subtle')
                    }
                    
                    pptx_buffer = self._create_enhanced_powerpoint(content_data, form_data)
                    file_name = f"{presentation.title}_{presentation_id}.pptx"
                    presentation.presentation_file.save(
                        file_name,
                        ContentFile(pptx_buffer.getvalue()),
                        save=True
                    )
                    presentation.mark_as_completed()
                    presentation.generated_content = json.dumps(content_data)
                    presentation.save()
                    logger.info(f"[process_claude_callback] Enhanced presentation completed: {presentation_id}")
                else:
                    logger.warning(f"[process_claude_callback] No valid content/slides or PPTX unavailable.")
                    error_msg = "No content received from Claude API or PPTX unavailable"
                    if not PPTX_AVAILABLE:
                        error_msg += " (python-pptx not installed)"
                    presentation.mark_as_failed(error_msg)
                    
            elif callback_data.get('status') == 'failed':
                error_message = callback_data.get('error', 'Unknown error from Lambda')
                logger.info(f"[process_claude_callback] Marking as failed: {error_message}")
                presentation.mark_as_failed(error_message)
                
            return True
            
        except Presentation.DoesNotExist:
            logger.error(f"[process_claude_callback] Presentation not found: {callback_data.get('presentation_id')}")
            return False
        except Exception as e:
            logger.error(f"[process_claude_callback] Callback processing error: {str(e)}", exc_info=True)
            return False
        
        # Enhanced Lambda function with visual intelligence prompting

def generate_enhanced_claude_response_with_visuals(query: str, design_options: dict, group_id: str) -> dict:
    """
    Generate enhanced response with specific visual instructions for programmatic creation
    """
    try:
        logger.info(f"Generating enhanced Claude response with visual intelligence")
        start_time = time.time()
        
        # Extract design preferences
        design_theme = design_options.get('design_theme', 'clean-minimal')
        layout_style = design_options.get('layout_style', 'balanced')
        audience = design_options.get('audience', 'business')
        slide_count = design_options.get('slide_count', 10)
        include_charts = design_options.get('include_charts', True)
        include_icons = design_options.get('include_icons', True)
        
        # Enhanced system prompt with visual intelligence
        system_prompt = f"""
        You are an expert presentation designer and content creator who also specifies visual elements for programmatic generation.

        DESIGN REQUIREMENTS:
        - Theme: {design_theme}
        - Layout Style: {layout_style}
        - Target Audience: {audience}
        - Number of slides: {slide_count}
        - Include charts/visuals: {include_charts}
        - Include icons: {include_icons}

        CRITICAL: For each slide, you must include specific VISUAL_INSTRUCTIONS in your content to guide programmatic chart/visual creation.

        VISUAL_INSTRUCTIONS FORMAT:
        When you want charts or visuals, include this special marker in your content:

        [VISUAL: chart_type | data_hint | style_preference]

        Examples:
        - [VISUAL: bar_chart | cost_savings_30_percent_performance_40_percent | comparison]
        - [VISUAL: timeline | week_2_discovery_week_5_poc_week_12_production | milestone]
        - [VISUAL: pie_chart | 2_architects_3_engineers_1_dba_2_developers | team_composition]
        - [VISUAL: process_flow | assess_migrate_validate_optimize | horizontal]
        - [VISUAL: architecture | aws_vpc_s3_rds_ec2 | cloud_infrastructure]

        CHART TYPES AVAILABLE:
        - bar_chart: For comparisons, percentages, before/after
        - pie_chart: For compositions, allocations, distributions  
        - timeline: For schedules, milestones, phases
        - process_flow: For workflows, methodologies, steps
        - architecture: For system diagrams, infrastructure
        - infographic: For concepts, frameworks, models

        OUTPUT FORMAT:
        Structure your response as individual slides with clear titles and include VISUAL_INSTRUCTIONS where appropriate:

        ## Slide 1: [Title]
        [Content with visual instructions if needed]
        • [Key point 1]
        • [Key point 2]
        [VISUAL: chart_type | specific_data | style] (if visual needed)

        CONTENT GUIDELINES:
        1. Create compelling, audience-appropriate titles
        2. Keep content concise but informative  
        3. Use bullet points for key takeaways
        4. Include VISUAL_INSTRUCTIONS for slides that would benefit from charts/graphics
        5. Provide specific data hints in VISUAL_INSTRUCTIONS for accurate chart creation
        6. Ensure logical flow between slides
        7. Include a strong opening and closing slide

        Make the content engaging, professional, and perfectly suited for the {design_theme} theme and {audience} audience.
        """
        
        user_message = f"""
        Create a {slide_count}-slide presentation about: {query}
        
        Target audience: {audience}
        Design theme: {design_theme}
        Layout preference: {layout_style}
        
        IMPORTANT: Include VISUAL_INSTRUCTIONS markers wherever charts, graphs, or diagrams would enhance the content. Be specific about the data and chart type needed.
        
        For example, if discussing costs, include: [VISUAL: bar_chart | current_100k_optimized_70k | cost_comparison]
        """
        
        response = bedrock_runtime.invoke_model(
            modelId=CLAUDE_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "system": system_prompt,
                "messages": [
                    {
                        "role": "user",
                        "content": user_message
                    }
                ],
                "max_tokens": MAX_TOKENS,
                "temperature": TEMPERATURE
            })
        )
        
        response_body = json.loads(response["body"].read())
        raw_content = response_body["content"][0]["text"]
        
        # Parse the response and extract visual instructions
        structured_content = parse_claude_content_with_visual_instructions(raw_content, design_options)
        
        elapsed_time = time.time() - start_time
        logger.info(f"Generated enhanced Claude response with visuals in {elapsed_time:.2f}s")
        
        return structured_content
        
    except Exception as exc:
        logger.error(f"Error generating enhanced Claude response: {exc}", exc_info=True)
        return create_error_response(str(exc))

def parse_claude_content_with_visual_instructions(content: str, design_options: dict) -> dict:
    """
    Parse Claude's content and extract both text and visual instructions
    """
    import re
    
    slides = []
    
    # Split into slides
    slide_sections = re.split(r'## Slide \d+:', content)
    slide_sections = [s.strip() for s in slide_sections if s.strip()]
    
    for idx, section in enumerate(slide_sections):
        lines = section.split('\n')
        title = lines[0].strip() if lines else f"Slide {idx+1}"
        
        # Extract visual instructions
        visual_match = re.search(r'\[VISUAL:\s*([^|]+)\s*\|\s*([^|]+)\s*\|\s*([^\]]+)\]', section)
        visual_instruction = None
        
        if visual_match:
            chart_type, data_hint, style_preference = visual_match.groups()
            visual_instruction = {
                'type': chart_type.strip(),
                'data_hint': data_hint.strip(),
                'style': style_preference.strip(),
                'suggested_data': extract_data_from_hint(data_hint.strip())
            }
            # Remove visual instruction from content
            section = re.sub(r'\[VISUAL:[^\]]+\]', '', section)
        
        # Extract bullets and content
        bullets = []
        content_text = ""
        
        for line in lines[1:]:
            line = line.strip()
            if line.startswith(('•', '*', '-')):
                bullets.append(line.strip('•*- ').strip())
            elif line and not line.startswith('[VISUAL'):
                content_text += line + " "
        
        slide_data = {
            'title': title,
            'content': content_text.strip(),
            'bullets': bullets,
            'slide_type': 'title' if idx == 0 else 'content',
            'slide_number': idx + 1
        }
        
        # Add visual instruction if present
        if visual_instruction:
            slide_data['visual_instruction'] = visual_instruction
            slide_data['design_hints'] = ['custom_visual']
        
        slides.append(slide_data)
    
    return {
        'slides': slides,
        'design_options': design_options,
        'total_slides': len(slides),
        'theme': design_options.get('design_theme', 'clean-minimal'),
        'has_visual_instructions': any('visual_instruction' in slide for slide in slides),
        'generated_at': time.time()
    }

def extract_data_from_hint(data_hint: str) -> dict:
    """
    Extract structured data from LLM's data hint for chart creation
    """
    data_hint = data_hint.lower()
    
    # Extract percentages
    percentages = re.findall(r'(\d+)_?percent', data_hint)
    
    # Extract numeric values with units  
    numbers = re.findall(r'(\d+(?:\.\d+)?)_?(k|tb|gb|mb|weeks?|months?|people?)', data_hint)
    
    # Extract categories/labels
    categories = [part for part in data_hint.split('_') if not re.match(r'\d', part) and part not in ['percent', 'k', 'tb', 'gb', 'mb']]
    
    return {
        'percentages': [int(p) for p in percentages],
        'numbers': [(float(n), unit) for n, unit in numbers],
        'categories': categories[:6],  # Limit to 6 categories
        'raw_hint': data_hint
    }

def create_error_response(error_message: str) -> dict:
    """Create error response structure"""
    return {
        'slides': [{
            'title': 'Error',
            'content': f'Sorry, I encountered an error: {error_message}',
            'bullets': [],
            'slide_type': 'error'
        }],
        'design_options': {},
        'total_slides': 1,
        'theme': 'clean-minimal',
        'has_visual_instructions': False,
        'generated_at': time.time()
    }
# Enhanced PowerPoint service that uses LLM visual instructions

def _create_intelligent_chart(self, slide, visual_instruction, theme_config):
    """
    Create charts based on LLM's specific visual instructions
    """
    chart_type = visual_instruction['type']
    data_hint = visual_instruction['data_hint'] 
    style = visual_instruction['style']
    suggested_data = visual_instruction['suggested_data']
    
    # Chart dimensions
    chart_left = Inches(5.5)
    chart_top = Inches(1.5)
    chart_width = Inches(4)
    chart_height = Inches(4.5)
    
    try:
        if chart_type == 'bar_chart':
            self._create_intelligent_bar_chart(slide, chart_left, chart_top, chart_width, chart_height,
                                             suggested_data, style, theme_config)
                                             
        elif chart_type == 'pie_chart':
            self._create_intelligent_pie_chart(slide, chart_left, chart_top, chart_width, chart_height,
                                             suggested_data, style, theme_config)
                                             
        elif chart_type == 'timeline':
            self._create_intelligent_timeline(slide, chart_left, chart_top, chart_width, chart_height,
                                            suggested_data, style, theme_config)
                                            
        elif chart_type == 'process_flow':
            self._create_intelligent_process_flow(slide, chart_left, chart_top, chart_width, chart_height,
                                                suggested_data, style, theme_config)
                                                
        elif chart_type == 'architecture':
            self._create_architecture_diagram(slide, chart_left, chart_top, chart_width, chart_height,
                                            suggested_data, style, theme_config)
                                            
        else:
            # Fallback to smart placeholder
            self._create_intelligent_placeholder(slide, chart_left, chart_top, chart_width, chart_height,
                                               visual_instruction, theme_config)
                                               
    except Exception as e:
        logger.warning(f"Failed to create intelligent chart: {e}")
        self._create_intelligent_placeholder(slide, chart_left, chart_top, chart_width, chart_height,
                                           visual_instruction, theme_config)

def _create_intelligent_bar_chart(self, slide, left, top, width, height, suggested_data, style, theme_config):
    """Create bar chart using LLM-suggested data structure"""
    
    # Use LLM's data hints to create meaningful chart
    percentages = suggested_data.get('percentages', [])
    categories = suggested_data.get('categories', [])
    
    if percentages and categories:
        # Create chart from LLM suggestions
        chart_data = CategoryChartData()
        
        # Use LLM-suggested categories
        chart_categories = categories[:len(percentages)] if len(categories) >= len(percentages) else [f"Item {i+1}" for i in range(len(percentages))]
        chart_data.categories = chart_categories
        
        # Use LLM-suggested values
        chart_data.add_series('Values', percentages)
        
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.COLUMN_CLUSTERED, left, top, width, height, chart_data
        ).chart
        
        # Style based on LLM preference
        if style == 'comparison':
            chart.chart_title.text_frame.text = "Comparison Analysis"
        elif style == 'performance':
            chart.chart_title.text_frame.text = "Performance Metrics"
        else:
            chart.chart_title.text_frame.text = "Data Analysis"
            
        # Apply theme colors
        series = chart.series[0]
        series.format.fill.solid()
        series.format.fill.fore_color.rgb = theme_config['colors']['primary']
        
    else:
        # Fallback to generic chart
        self._create_generic_bar_chart(slide, left, top, width, height, theme_config)

def _create_intelligent_pie_chart(self, slide, left, top, width, height, suggested_data, style, theme_config):
    """Create pie chart using LLM-suggested team/resource composition"""
    
    categories = suggested_data.get('categories', [])
    numbers = suggested_data.get('numbers', [])
    
    if categories and numbers:
        # Extract numeric values for pie slices
        values = [num for num, unit in numbers if isinstance(num, (int, float))]
        
        if len(values) >= len(categories):
            values = values[:len(categories)]
        else:
            # Pad with estimated values
            values.extend([1] * (len(categories) - len(values)))
            
        chart_data = CategoryChartData()
        chart_data.categories = categories[:6]  # Limit to 6 slices
        chart_data.add_series('Distribution', values[:6])
        
        chart = slide.shapes.add_chart(
            XL_CHART_TYPE.PIE, left, top, width, height, chart_data
        ).chart
        
        if style == 'team_composition':
            chart.chart_title.text_frame.text = "Team Composition"
        elif style == 'resource_allocation':
            chart.chart_title.text_frame.text = "Resource Allocation"
        else:
            chart.chart_title.text_frame.text = "Distribution"
            
        chart.has_legend = True
        chart.legend.position = XL_LEGEND_POSITION.RIGHT

def _create_intelligent_timeline(self, slide, left, top, width, height, suggested_data, style, theme_config):
    """Create timeline using LLM-suggested milestones"""
    
    categories = suggested_data.get('categories', [])
    
    # Look for time-related terms
    time_items = []
    for category in categories:
        if any(time_word in category for time_word in ['week', 'month', 'phase', 'quarter']):
            time_items.append(category)
    
    if not time_items:
        time_items = categories[:5]  # Use first 5 categories as timeline items
    
    # Create visual timeline
    item_count = len(time_items)
    if item_count == 0:
        return
        
    step_width = width / max(item_count, 1)
    
    for i, item in enumerate(time_items):
        # Timeline milestone box
        box_left = left + (i * step_width)
        box_top = top + height * 0.3
        box_width = step_width * 0.8
        box_height = height * 0.4
        
        milestone_box = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, box_left, box_top, box_width, box_height
        )
        milestone_box.fill.solid()
        milestone_box.fill.fore_color.rgb = theme_config['colors']['primary']
        milestone_box.line.color.rgb = theme_config['colors']['secondary']
        
        # Add milestone text
        text_frame = milestone_box.text_frame
        text_frame.clear()
        p = text_frame.paragraphs[0]
        p.text = item.replace('_', ' ').title()[:20]  # Format and limit text
        p.font.size = Pt(10)
        p.font.color.rgb = RGBColor(255, 255, 255)
        p.alignment = PP_ALIGN.CENTER
        
        # Connect milestones with arrows
        if i < item_count - 1:
            arrow_left = box_left + box_width
            arrow_top = box_top + box_height / 2 - Pt(10)
            arrow_width = step_width * 0.2
            arrow_height = Pt(20)
            
            arrow = slide.shapes.add_shape(
                MSO_SHAPE.RIGHT_ARROW, arrow_left, arrow_top, arrow_width, arrow_height
            )
            arrow.fill.solid()
            arrow.fill.fore_color.rgb = theme_config['colors']['secondary']
            arrow.line.fill.background()

def _create_architecture_diagram(self, slide, left, top, width, height, suggested_data, style, theme_config):
    """Create architecture diagram using LLM suggestions"""
    
    categories = suggested_data.get('categories', [])
    
    # Look for architecture-related terms
    aws_services = []
    for category in categories:
        if any(aws_term in category for aws_term in ['aws', 's3', 'ec2', 'rds', 'vpc', 'lambda']):
            aws_services.append(category)
    
    if not aws_services:
        aws_services = categories[:4]  # Use first 4 as architecture components
    
    # Create architecture components in grid
    cols = 2
    rows = (len(aws_services) + 1) // 2
    comp_width = width / cols
    comp_height = height / rows
    
    for i, service in enumerate(aws_services[:6]):  # Limit to 6 components
        col = i % cols
        row = i // cols
        
        comp_left = left + (col * comp_width) + comp_width * 0.1
        comp_top = top + (row * comp_height) + comp_height * 0.1
        comp_w = comp_width * 0.8
        comp_h = comp_height * 0.8
        
        # Service component box
        service_box = slide.shapes.add_shape(
            MSO_SHAPE.ROUNDED_RECTANGLE, comp_left, comp_top, comp_w, comp_h
        )
        service_box.fill.solid()
        service_box.fill.fore_color.rgb = theme_config['colors']['accent']
        service_box.line.color.rgb = theme_config['colors']['primary']
        service_box.line.width = Pt(2)
        
        # Service label
        text_frame = service_box.text_frame
        text_frame.clear()
        p = text_frame.paragraphs[0]
        p.text = service.replace('_', ' ').upper()
        p.font.size = Pt(12)
        p.font.color.rgb = theme_config['colors']['text']
        p.alignment = PP_ALIGN.CENTER
        p.font.bold = True

def _create_intelligent_placeholder(self, slide, left, top, width, height, visual_instruction, theme_config):
    """Create intelligent placeholder with LLM context"""
    
    chart_type = visual_instruction['type']
    data_hint = visual_instruction['data_hint']
    
    placeholder = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, left, top, width, height
    )
    placeholder.fill.solid()
    placeholder.fill.fore_color.rgb = theme_config['colors']['accent']
    placeholder.line.color.rgb = theme_config['colors']['primary']
    placeholder.line.width = Pt(2)
    
    # Smart icon selection based on LLM instruction
    icons = {
        'bar_chart': '📊',
        'pie_chart': '🥧', 
        'timeline': '📅',
        'process_flow': '⚙️',
        'architecture': '🏗️',
        'infographic': '📋'
    }
    
    icon = icons.get(chart_type, '📈')
    
    # Create contextual placeholder text
    context_text = data_hint.replace('_', ' ').title()[:30]
    
    text_frame = placeholder.text_frame
    text_frame.clear()
    p = text_frame.paragraphs[0]
    p.text = f"{icon}\n{chart_type.replace('_', ' ').title()}\n{context_text}"
    p.font.size = Pt(14)
    p.font.color.rgb = theme_config['colors']['secondary']
    p.alignment = PP_ALIGN.CENTER
    p.font.bold = True

# Enhanced slide creation method
def _create_enhanced_content_slide_with_llm_visuals(self, prs, slide_data, theme_config, form_data, slide_index):
    """Create content slide using LLM visual instructions"""
    
    slide_layout = prs.slide_layouts[5]  # Blank layout for custom design
    slide = prs.slides.add_slide(slide_layout)
    
    # Set background
    if theme_config['design_theme'] != 'clean-minimal':
        self._set_slide_background(slide, theme_config)
    
    # Add title
    title_left = Inches(0.5)
    title_top = Inches(0.2)
    title_width = Inches(9)
    title_height = Inches(1)
    
    title_box = slide.shapes.add_textbox(title_left, title_top, title_width, title_height)
    title_frame = title_box.text_frame
    title_p = title_frame.paragraphs[0]
    title_p.text = slide_data['title']
    title_p.font.name = theme_config['fonts']['title']
    title_p.font.size = Pt(theme_config['font_sizes']['title'])
    title_p.font.color.rgb = theme_config['colors']['primary']
    title_p.font.bold = True
    
    # Check if LLM provided visual instructions
    if 'visual_instruction' in slide_data and theme_config['include_charts']:
        # Create intelligent chart based on LLM instructions
        self._create_intelligent_chart(slide, slide_data['visual_instruction'], theme_config)
        # Add text content alongside chart
        self._add_text_content_with_chart(slide, slide_data, theme_config)
    else:
        # Add regular enhanced text content
        self._add_enhanced_text_content(slide, slide_data, theme_config, {})
    
    return slide
# Enhanced Lambda function with layout-specific content generation

def get_layout_specific_guidance(layout_style: str) -> str:
    """Get specific content guidance for each layout style"""
    
    guidance = {
        'balanced': """
        BALANCED LAYOUT GUIDANCE:
        - Provide moderate detail in both text and visual suggestions
        - Content should be 2-3 sentences per slide
        - Include 4-5 bullet points maximum
        - Suggest charts for data-heavy slides
        - Balance information density with visual appeal
        
        CONTENT STRUCTURE:
        - Brief introductory content (2-3 sentences)
        - 4-5 focused bullet points
        - Include [VISUAL] instructions for 60% of slides
        """,
        
        'text-heavy': """
        TEXT-HEAVY LAYOUT GUIDANCE:
        - Provide comprehensive, detailed content
        - Content should be 4-6 sentences per slide with full explanations
        - Include 6-10 bullet points, organized by categories
        - Use category headers (e.g., "Key Benefits:", "Implementation Steps:")
        - Minimize visual suggestions - use only when absolutely essential
        - Focus on thorough information delivery
        
        CONTENT STRUCTURE:
        - Detailed introductory paragraph (4-6 sentences)
        - Categorized bullet points with headers
        - Sub-bullets for detailed explanations
        - Include [VISUAL] instructions for only 20% of slides (most important data)
        """,
        
        'visual-heavy': """
        VISUAL-HEAVY LAYOUT GUIDANCE:
        - Provide concise, chart-supporting content
        - Content should be 1-2 sentences maximum per slide
        - Include only 3-4 key bullet points (short and impactful)
        - Heavily emphasize visual suggestions with specific data
        - Every slide with data should have a [VISUAL] instruction
        - Focus on visual storytelling
        
        CONTENT STRUCTURE:
        - Very brief content summary (1-2 sentences)
        - 3-4 concise bullet points (max 60 characters each)
        - Include [VISUAL] instructions for 80% of slides
        - Provide specific data in visual instructions
        """,
        
        'minimal': """
        MINIMAL LAYOUT GUIDANCE:
        - Provide only essential, high-impact content
        - Content should be 1 key sentence per slide (max 20 words)
        - Include maximum 1 supporting bullet point
        - Avoid visual suggestions - focus on powerful messaging
        - Each slide should convey ONE key insight
        - Use impactful, memorable language
        
        CONTENT STRUCTURE:
        - Single powerful statement (15-20 words max)
        - One supporting detail if absolutely necessary
        - No [VISUAL] instructions - rely on typography and white space
        - Focus on emotional impact and memorability
        """
    }
    
    return guidance.get(layout_style, guidance['balanced'])

def generate_layout_optimized_claude_response(query: str, design_options: dict, group_id: str) -> dict:
    """
    Generate Claude response optimized for specific layout style
    """
    try:
        logger.info(f"Generating layout-optimized response for {design_options.get('layout_style', 'balanced')}")
        start_time = time.time()
        
        # Extract design preferences
        design_theme = design_options.get('design_theme', 'clean-minimal')
        layout_style = design_options.get('layout_style', 'balanced')
        audience = design_options.get('audience', 'business')
        slide_count = design_options.get('slide_count', 10)
        include_charts = design_options.get('include_charts', True)
        include_icons = design_options.get('include_icons', True)
        
        # Get layout-specific guidance
        layout_guidance = get_layout_specific_guidance(layout_style)
        
        # Create layout-optimized system prompt
        system_prompt = f"""
        You are an expert presentation designer creating content optimized for a {layout_style.upper()} layout style.

        DESIGN REQUIREMENTS:
        - Theme: {design_theme}
        - Layout Style: {layout_style}
        - Target Audience: {audience}
        - Number of slides: {slide_count}
        - Include charts/visuals: {include_charts}
        - Include icons: {include_icons}

        {layout_guidance}

        VISUAL INSTRUCTIONS (when needed):
        Use this format for chart suggestions: [VISUAL: chart_type | data_hint | style_preference]

        Available chart types:
        - bar_chart: For comparisons, percentages, metrics
        - pie_chart: For distributions, compositions, allocations
        - timeline: For schedules, phases, milestones
        - process_flow: For workflows, methodologies, steps
        - architecture: For system designs, infrastructure
        - infographic: For concepts, frameworks, relationships

        LAYOUT-SPECIFIC EXAMPLES:

        BALANCED LAYOUT EXAMPLE:
        ## Slide 3: Migration Strategy Overview
        Our migration approach follows a phased methodology designed to minimize risk while maximizing efficiency. This strategy balances speed with thoroughness to ensure successful outcomes.
        • Phase 1: Assessment and planning (2 weeks)
        • Phase 2: Pilot migration (3 weeks)  
        • Phase 3: Full production migration (4 weeks)
        • Phase 4: Optimization and monitoring (2 weeks)
        [VISUAL: timeline | phase1_2weeks_phase2_3weeks_phase3_4weeks_phase4_2weeks | project_timeline]

        TEXT-HEAVY LAYOUT EXAMPLE:
        ## Slide 3: Comprehensive Migration Strategy Analysis
        Our migration strategy encompasses a multi-faceted approach that addresses technical, operational, and business continuity requirements. The methodology has been developed based on industry best practices and lessons learned from similar enterprise transformations. Each phase includes specific deliverables, success criteria, and risk mitigation strategies to ensure optimal outcomes.

        **Technical Considerations:**
        • Infrastructure compatibility assessment and remediation planning
        • Data integrity validation protocols and automated testing frameworks
        • Security compliance verification across all system components
        • Performance baseline establishment and optimization targets

        **Operational Requirements:**
        • Staff training programs for new technologies and processes
        • Change management protocols and communication strategies
        • Backup and recovery procedure validation and testing
        • 24/7 support model implementation during critical phases

        VISUAL-HEAVY LAYOUT EXAMPLE:
        ## Slide 3: Migration Timeline
        Phased approach over 11 weeks.
        • Assessment: 2 weeks
        • Pilot: 3 weeks
        • Production: 4 weeks
        [VISUAL: timeline | week1_assessment_week3_pilot_week6_production_week11_complete | milestone_timeline]

        MINIMAL LAYOUT EXAMPLE:
        ## Slide 3: Migration Strategy
        Phased approach minimizes risk and downtime.
        • 11-week timeline with built-in safety margins

        OUTPUT FORMAT:
        Structure your response as slides with the format appropriate for {layout_style} layout:

        ## Slide 1: [Title]
        [Content appropriate for {layout_style} layout]
        • [Bullet points as specified in guidance]
        [VISUAL instructions if appropriate for layout style]

        Make the content perfectly suited for {layout_style} layout, {audience} audience, and {design_theme} theme.
        """
        
        user_message = f"""
        Create a {slide_count}-slide presentation about: {query}
        
        CRITICAL REQUIREMENTS:
        - Optimize content specifically for {layout_style.upper()} layout
        - Target audience: {audience}  
        - Design theme: {design_theme}
        - Follow the content density and structure guidelines for {layout_style} layout
        
        {get_layout_specific_examples(layout_style)}
        
        Ensure every slide follows the {layout_style} layout principles exactly.
        """
        
        response = bedrock_runtime.invoke_model(
            modelId=CLAUDE_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps({
                "anthropic_version": "bedrock-2023-05-31",
                "system": system_prompt,
                "messages": [
                    {
                        "role": "user", 
                        "content": user_message
                    }
                ],
                "max_tokens": MAX_TOKENS,
                "temperature": TEMPERATURE
            })
        )
        
        response_body = json.loads(response["body"].read())
        raw_content = response_body["content"][0]["text"]
        
        # Parse with layout-specific processing
        structured_content = parse_layout_optimized_content(raw_content, design_options)
        
        elapsed_time = time.time() - start_time
        logger.info(f"Generated {layout_style} layout content in {elapsed_time:.2f}s")
        
        return structured_content
        
    except Exception as exc:
        logger.error(f"Error generating layout-optimized response: {exc}", exc_info=True)
        return create_error_response(str(exc))

def get_layout_specific_examples(layout_style: str) -> str:
    """Provide layout-specific examples to guide Claude"""
    
    examples = {
        'balanced': """
        BALANCED LAYOUT EXAMPLE - Equal text and visual space:
        - 2-3 sentences of content + 4-5 bullets + chart suggestion
        - Visual suggestions for data-heavy slides (60% of slides)
        """,
        
        'text-heavy': """
        TEXT-HEAVY LAYOUT EXAMPLE - Maximum information:
        - 4-6 sentences of detailed content + 6-10 categorized bullets
        - Minimal visual suggestions (20% of slides only)  
        - Focus on comprehensive information delivery
        """,
        
        'visual-heavy': """  
        VISUAL-HEAVY LAYOUT EXAMPLE - Maximum visual impact:
        - 1-2 sentences max + 3-4 short bullets + strong visual
        - Visual suggestions for most slides (80% of slides)
        - Content supports visuals, not vice versa
        """,
        
        'minimal': """
        MINIMAL LAYOUT EXAMPLE - Essential message only:
        - 1 key sentence (15-20 words) + 1 supporting bullet max
        - No visual suggestions - rely on typography and white space
        - One powerful insight per slide
        """
    }
    
    return examples.get(layout_style, examples['balanced'])

def parse_layout_optimized_content(content: str, design_options: dict) -> dict:
    """
    Parse Claude content with layout-specific validation
    """
    layout_style = design_options.get('layout_style', 'balanced')
    
    # Standard parsing
    structured_content = parse_claude_content_with_visual_instructions(content, design_options)
    
    # Layout-specific validation and adjustment
    for slide in structured_content['slides']:
        slide = validate_slide_for_layout(slide, layout_style)
    
    # Add layout metadata
    structured_content['layout_optimized'] = True
    structured_content['layout_validation'] = f"Content optimized for {layout_style} layout"
    
    return structured_content

def validate_slide_for_layout(slide: dict, layout_style: str) -> dict:
    """
    Validate and adjust slide content for specific layout requirements
    """
    if layout_style == 'text-heavy':
        # Ensure sufficient content for text-heavy layout
        if len(slide.get('content', '')) < 200:
            slide['content'] += " This content has been expanded to provide comprehensive coverage of the topic with detailed explanations and thorough analysis."
        
        # Ensure adequate bullet points
        bullets = slide.get('bullets', [])
        while len(bullets) < 5:
            bullets.append(f"Additional important consideration for this topic area")
        slide['bullets'] = bullets[:10]  # Cap at 10
        
    elif layout_style == 'visual-heavy':
        # Limit content for visual-heavy layout
        if len(slide.get('content', '')) > 150:
            slide['content'] = slide['content'][:150] + "..."
        
        # Limit bullets
        slide['bullets'] = slide.get('bullets', [])[:4]
        
        # Ensure visual instruction exists for data slides
        title_lower = slide.get('title', '').lower()
        if any(keyword in title_lower for keyword in ['data', 'analysis', 'results', 'metrics', 'performance']):
            if 'visual_instruction' not in slide:
                slide['visual_instruction'] = {
                    'type': 'bar_chart',
                    'data_hint': 'performance_metrics_comparison',
                    'style': 'comparison',
                    'suggested_data': {'categories': ['current', 'target'], 'percentages': [100, 130]}
                }
                slide['design_hints'] = ['custom_visual']
        
    elif layout_style == 'minimal':
        # Drastically reduce content for minimal layout
        content = slide.get('content', '')
        if content:
            # Take first sentence only
            first_sentence = content.split('.')[0] + '.'
            slide['content'] = first_sentence[:100] + "..." if len(first_sentence) > 100 else first_sentence
        
        # Keep only most important bullet
        bullets = slide.get('bullets', [])
        slide['bullets'] = bullets[:1] if bullets else []
        
        # Remove visual instructions for minimal layout
        if 'visual_instruction' in slide:
            del slide['visual_instruction']
        slide['design_hints'] = ['minimal_focus']
    
    # Balanced layout is already optimized by default
    
    return slide