"""
Enhanced Lambda function for generating beautiful presentations using Claude.
Supports advanced design themes, layouts, and visual intelligence.
Matches the sophistication of the services.py implementation.
"""

import os
import logging
import time
import json
import boto3
import re

with open(os.path.join(os.path.dirname(__file__), "config.json")) as f:
    CONFIG = json.load(f)

logger = logging.getLogger()
logger.setLevel(logging.INFO)

CLAUDE_MODEL_ID = CONFIG["CLAUDE_MODEL_ID"]
MAX_TOKENS = CONFIG["MAX_TOKENS"]
TEMPERATURE = CONFIG["TEMPERATURE"]

bedrock_runtime = boto3.client("bedrock-runtime")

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
        
        # Get layout-specific guidance
        layout_guidance = get_layout_specific_guidance(layout_style)
        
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

        {layout_guidance}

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

def parse_claude_content_with_visual_instructions(content: str, design_options: dict) -> dict:
    """
    Parse Claude's content and extract both text and visual instructions
    """
    layout_style = design_options.get('layout_style', 'balanced')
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
        
        # Validate and adjust for layout style
        slide_data = validate_slide_for_layout(slide_data, layout_style)
        
        slides.append(slide_data)
    
    return {
        'slides': slides,
        'design_options': design_options,
        'total_slides': len(slides),
        'theme': design_options.get('design_theme', 'clean-minimal'),
        'has_visual_instructions': any('visual_instruction' in slide for slide in slides),
        'layout_optimized': True,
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

def validate_slide_for_layout(slide: dict, layout_style: str) -> dict:
    """
    Validate and adjust slide content for specific layout requirements
    """
    if layout_style == 'text-heavy':
        # Ensure sufficient content for text-heavy layout
        if len(slide.get('content', '')) < 200:
            slide['content'] += " This content provides comprehensive coverage with detailed explanations and thorough analysis of all relevant aspects."
        
        # Ensure adequate bullet points
        bullets = slide.get('bullets', [])
        while len(bullets) < 5:
            bullets.append(f"Additional important consideration for comprehensive understanding")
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

def get_theme_guidance(theme):
    """Get specific guidance for each theme"""
    guidance = {
        'modern-blue': """
        - Professional, tech-forward approach
        - Use contemporary language and examples
        - Emphasize innovation and progress
        - Include data-driven insights
        - Modern terminology and current trends
        """,
        'elegant-dark': """
        - Sophisticated, executive-level content
        - Premium language and high-end examples
        - Focus on strategy and leadership
        - Authoritative tone with gravitas
        - Luxury and quality-focused messaging
        """,
        'vibrant-gradient': """
        - Energetic, creative, and engaging tone
        - Use dynamic language and exciting examples
        - Appeal to emotions and aspirations
        - Include innovative and bold ideas
        - Youth-oriented and trend-conscious content
        """,
        'clean-minimal': """
        - Clear, concise, and straightforward content
        - Focus on essential information only
        - Academic or research-oriented approach
        - Precise language without flourishes
        - Data and fact-focused presentation
        """
    }
    return guidance.get(theme, guidance['clean-minimal'])

def get_audience_guidance(audience):
    """Get specific guidance for each audience type"""
    guidance = {
        'business': """
        - Professional terminology and business-focused examples
        - ROI, efficiency, and productivity themes
        - Corporate case studies and industry insights
        """,
        'academic': """
        - Scholarly approach with research-based content
        - Citations and evidence-based arguments
        - Theoretical frameworks and methodological approaches
        """,
        'students': """
        - Educational and learning-focused content
        - Clear explanations of concepts
        - Engaging examples and interactive elements
        """,
        'executives': """
        - High-level strategic content
        - Bottom-line impact and competitive advantage
        - Industry leadership and market positioning
        """,
        'technical': """
        - Technical depth and specialized terminology
        - Implementation details and technical specifications
        - Architecture diagrams and technical workflows
        """,
        'general': """
        - Accessible language avoiding jargon
        - Universal examples and broad appeal
        - Clear explanations of complex concepts
        """
    }
    return guidance.get(audience, guidance['business'])

def lambda_handler(event, context):
    """
    Enhanced AWS Lambda handler for generating beautiful presentations using Claude model.
    """
    try:
        # Parse event body
        body = event.get('body')
        if body and isinstance(body, str):
            payload = json.loads(body)
        else:
            payload = event if isinstance(event, dict) else {}
    except (ValueError, TypeError) as exc:
        return {
            'statusCode': 400,
            'body': json.dumps({'error': f'Invalid payload: {str(exc)}'})
        }

    # Extract basic information
    presentation_id = payload.get('presentation_id')
    topic = payload.get('topic')
    title = payload.get('title', '')
    group_id = payload.get('user_id', 'default-group')
    
    # Extract enhanced design options
    design_options = {
        'slide_count': int(payload.get('slide_count', 10)),
        'audience': payload.get('audience', 'business'),
        'design_theme': payload.get('design_theme', 'clean-minimal'),
        'layout_style': payload.get('layout_style', 'balanced'),
        'font_style': payload.get('font_style', 'modern'),
        'font_size': payload.get('font_size', 'medium'),
        'include_charts': payload.get('include_charts', True),
        'include_icons': payload.get('include_icons', True),
        'include_transitions': payload.get('include_transitions', False),
        'primary_color': payload.get('primary_color', '#007bff'),
        'secondary_color': payload.get('secondary_color', '#6c757d'),
        'animation_level': payload.get('animation_level', 'subtle')
    }
    
    logger.info(f"Processing presentation with enhanced options: {design_options}")
    
    # Generate enhanced content with visual intelligence
    generated_content = None
    status = 'completed'
    error = None
    
    try:
        generated_content = generate_enhanced_claude_response_with_visuals(topic, design_options, group_id)
        logger.info(f"Successfully generated {len(generated_content.get('slides', []))} slides with visual intelligence")
    except Exception as exc:
        logger.error(f"Content generation failed: {str(exc)}", exc_info=True)
        generated_content = None
        status = 'failed'
        error = str(exc)

    # Prepare response with enhanced data
    response_payload = {
        'presentation_id': presentation_id,
        'status': status,
        'content': generated_content,
        'error': error,
        'design_options': design_options,  # Pass design options back for PPT generation
        'design_theme': design_options['design_theme'],
        'layout_style': design_options['layout_style'],
        'font_style': design_options['font_style'],
        'font_size': design_options['font_size'],
        'include_charts': design_options['include_charts'],
        'include_icons': design_options['include_icons'],
        'primary_color': design_options['primary_color'],
        'secondary_color': design_options['secondary_color'],
        'animation_level': design_options['animation_level']
    }

    return {
        'statusCode': 200,
        'body': json.dumps(response_payload)
    }

def test_enhanced_locally():
    """Function for testing enhanced functionality locally"""
    event = {
        'body': json.dumps({
            "presentation_id": "test-123",
            "topic": "AWS Cloud Migration Strategy for Enterprise Applications",
            "slide_count": 8,
            "title": "Cloud Migration Strategy",
            "user_id": "demo-user",
            "audience": "executives",
            "design_theme": "modern-blue",
            "layout_style": "visual-heavy",
            "font_style": "modern",
            "font_size": "medium",
            "include_charts": True,
            "include_icons": True,
            "include_transitions": True,
            "primary_color": "#667eea",
            "secondary_color": "#764ba2",
            "animation_level": "moderate"
        })
    }
    
    result = lambda_handler(event, None)
    response_data = json.loads(result['body'])
    
    print("=" * 80)
    print("ENHANCED PRESENTATION GENERATION WITH VISUAL INTELLIGENCE TEST")
    print("=" * 80)
    print(f"Status: {response_data['status']}")
    print(f"Theme: {response_data.get('design_theme', 'N/A')}")
    print(f"Layout: {response_data.get('layout_style', 'N/A')}")
    print(f"Slides Generated: {len(response_data.get('content', {}).get('slides', []))}")
    print(f"Has Visual Instructions: {response_data.get('content', {}).get('has_visual_instructions', False)}")
    print(f"Layout Optimized: {response_data.get('content', {}).get('layout_optimized', False)}")
    
    if response_data.get('content') and response_data['content'].get('slides'):
        print("\nSample Slides with Visual Intelligence:")
        for i, slide in enumerate(response_data['content']['slides'][:3]):
            print(f"\n--- Slide {i+1}: {slide.get('title', 'No Title')} ---")
            print(f"Content: {slide.get('content', 'No content')[:100]}...")
            if slide.get('bullets'):
                print(f"Bullets: {len(slide['bullets'])} items")
            if slide.get('visual_instruction'):
                vi = slide['visual_instruction']
                print(f"Visual: {vi['type']} | Data: {vi['data_hint']} | Style: {vi['style']}")
    
    print("\n" + "=" * 80)

if __name__ == "__main__":
    test_enhanced_locally()