/**
 * Enhanced Dashboard JavaScript
 * Handles form validation, submission, and presentation management with beautification options
 */

// Dashboard configuration passed from Django template
let dashboardConfig = {
    csrfToken: '',
    urls: {
        dashboard: '',
        status: '',
        download: '',
        themePreview: '/api/theme-preview/'  // New endpoint for theme previews
    }
};

// Initialize enhanced dashboard functionality
document.addEventListener('DOMContentLoaded', function() {
    initializeEnhancedFormValidation();
    initializeAutoRefresh();
    initializeCharacterCounter();
    initializeDesignInteractions();
    setupGlobalErrorHandler();
    checkAllProcessingPresentations();
    console.log('Enhanced Dashboard initialized successfully');
});

/**
 * Initialize enhanced form validation with design options
 */
function initializeEnhancedFormValidation() {
    const form = document.getElementById('createForm');
    const submitBtn = document.getElementById('submitBtn');
    const titleInput = document.getElementById('title');
    const promptInput = document.getElementById('prompt');
    
    if (!form) return;
    
    // Real-time validation for basic fields
    if (titleInput) {
        titleInput.addEventListener('input', function() {
            validateField(this, this.value.trim().length >= 3, 'Title must be at least 3 characters');
            updateSubmitButtonState();
        });
    }
    
    if (promptInput) {
        promptInput.addEventListener('input', function() {
            validateField(this, this.value.trim().length >= 10, 'Description must be at least 10 characters');
            updateSubmitButtonState();
        });
    }
    
    // Enhanced form submission with design options
    form.addEventListener('submit', function(e) {
        if (!validateEnhancedForm()) {
            e.preventDefault();
            return false;
        }
        
        showEnhancedLoadingState(submitBtn);
        
        // Log selected design options for debugging
        const designOptions = collectDesignOptions();
        console.log('Submitting presentation with design options:', designOptions);
    });
}

/**
 * Validate the entire enhanced form including design options
 */
function validateEnhancedForm() {
    const titleInput = document.getElementById('title');
    const promptInput = document.getElementById('prompt');
    const designTheme = document.getElementById('design_theme');
    const layoutStyle = document.getElementById('layout_style');
    
    if (!titleInput || !promptInput) return false;
    
    const title = titleInput.value.trim();
    const prompt = promptInput.value.trim();
    
    let isValid = true;
    
    // Basic validation
    if (title.length < 3) {
        validateField(titleInput, false, 'Title must be at least 3 characters');
        isValid = false;
    }
    
    if (prompt.length < 10) {
        validateField(promptInput, false, 'Description must be at least 10 characters');
        isValid = false;
    }
    
    // Design options validation
    if (!designTheme || !designTheme.value) {
        showDesignError('Please select a design theme');
        isValid = false;
    }
    
    if (!layoutStyle || !layoutStyle.value) {
        showDesignError('Please select a layout style');
        isValid = false;
    }
    
    // Color validation
    const primaryColor = document.getElementById('primary_color');
    const secondaryColor = document.getElementById('secondary_color');
    
    if (primaryColor && !isValidHexColor(primaryColor.value)) {
        showDesignError('Please enter a valid primary color');
        isValid = false;
    }
    
    if (secondaryColor && !isValidHexColor(secondaryColor.value)) {
        showDesignError('Please enter a valid secondary color');
        isValid = false;
    }
    
    return isValid;
}

/**
 * Collect all design options from the form
 */
function collectDesignOptions() {
    return {
        design_theme: document.getElementById('design_theme')?.value || 'clean-minimal',
        layout_style: document.getElementById('layout_style')?.value || 'balanced',
        font_style: document.getElementById('font_style')?.value || 'modern',
        font_size: document.getElementById('font_size')?.value || 'medium',
        audience: document.getElementById('audience')?.value || 'business',
        include_charts: document.getElementById('include_charts')?.checked || false,
        include_icons: document.getElementById('include_icons')?.checked || false,
        include_transitions: document.getElementById('include_transitions')?.checked || false,
        primary_color: document.getElementById('primary_color')?.value || '#007bff',
        secondary_color: document.getElementById('secondary_color')?.value || '#6c757d',
        animation_level: document.getElementById('animation_level')?.value || 'subtle'
    };
}

/**
 * Initialize design interaction handlers
 */
function initializeDesignInteractions() {
    // Theme selection interactions
    initializeThemeSelection();
    
    // Layout selection interactions
    initializeLayoutSelection();
    
    // Font selection interactions
    initializeFontSelection();
    
    // Color picker interactions
    initializeColorPickers();
    
    // Advanced options interactions
    initializeAdvancedOptions();
}

/**
 * Initialize theme selection with preview functionality
 */
function initializeThemeSelection() {
    const themeCards = document.querySelectorAll('.theme-preview');
    
    themeCards.forEach(card => {
        card.addEventListener('click', function() {
            selectTheme(this);
            updateFormPreview();
        });
        
        // Add hover effects
        card.addEventListener('mouseenter', function() {
            if (!this.classList.contains('selected')) {
                this.style.transform = 'translateY(-4px)';
                this.style.boxShadow = '0 12px 30px rgba(0,0,0,0.2)';
            }
        });
        
        card.addEventListener('mouseleave', function() {
            if (!this.classList.contains('selected')) {
                this.style.transform = '';
                this.style.boxShadow = '';
            }
        });
    });
}

/**
 * Initialize layout selection
 */
function initializeLayoutSelection() {
    const layoutOptions = document.querySelectorAll('.layout-option');
    
    layoutOptions.forEach(option => {
        option.addEventListener('click', function() {
            selectLayout(this);
            updateLayoutDescription();
        });
    });
}

/**
 * Initialize font selection
 */
function initializeFontSelection() {
    const fontOptions = document.querySelectorAll('.font-preview');
    
    fontOptions.forEach(option => {
        option.addEventListener('click', function() {
            selectFont(this);
            updateFontPreview();
        });
    });
}

/**
 * Initialize color picker interactions
 */
function initializeColorPickers() {
    const primaryColor = document.getElementById('primary_color');
    const secondaryColor = document.getElementById('secondary_color');
    
    if (primaryColor) {
        primaryColor.addEventListener('change', function() {
            updateColorPreview('primary', this.value);
        });
    }
    
    if (secondaryColor) {
        secondaryColor.addEventListener('change', function() {
            updateColorPreview('secondary', this.value);
        });
    }
}

/**
 * Initialize advanced options
 */
function initializeAdvancedOptions() {
    // Toggle switches
    const toggles = document.querySelectorAll('.toggle-switch input');
    toggles.forEach(toggle => {
        toggle.addEventListener('change', function() {
            updateAdvancedOptionPreview(this.name, this.checked);
        });
    });
    
    // Animation level selector
    const animationLevel = document.getElementById('animation_level');
    if (animationLevel) {
        animationLevel.addEventListener('change', function() {
            updateAnimationPreview(this.value);
        });
    }
}

/**
 * Show enhanced loading state with design information
 */
function showEnhancedLoadingState(submitBtn) {
    if (!submitBtn) return;
    
    const designOptions = collectDesignOptions();
    const themeName = getThemeName(designOptions.design_theme);
    
    const originalText = submitBtn.innerHTML;
    submitBtn.innerHTML = `
        <span class="loading-spinner me-2"></span>
        Creating ${themeName} Presentation...
    `;
    submitBtn.disabled = true;
    
    // Show additional loading information
    showDesignLoadingToast(designOptions);
    
    // Re-enable after timeout (in case of error)
    setTimeout(() => {
        submitBtn.innerHTML = originalText;
        submitBtn.disabled = false;
    }, 45000); // Longer timeout for enhanced processing
}

/**
 * Show design-specific loading toast
 */
function showDesignLoadingToast(designOptions) {
    if (window.AppUtils && window.AppUtils.showToast) {
        const message = `Generating presentation with ${getThemeName(designOptions.design_theme)} theme and ${designOptions.layout_style} layout...`;
        window.AppUtils.showToast(message, 'info', 5000);
    }
}

/**
 * Get user-friendly theme name
 */
function getThemeName(themeId) {
    const themeNames = {
        'modern-blue': 'Modern Blue',
        'elegant-dark': 'Elegant Dark',
        'vibrant-gradient': 'Vibrant',
        'clean-minimal': 'Clean & Minimal'
    };
    return themeNames[themeId] || 'Custom';
}

/**
 * Update form preview based on current selections
 */
function updateFormPreview() {
    const selectedTheme = document.querySelector('.theme-preview.selected');
    if (!selectedTheme) return;
    
    const theme = selectedTheme.dataset.theme;
    
    // Update preview elements if they exist
    updateSubmitButtonStyle(theme);
    updateFormColors(theme);
}

/**
 * Update submit button style based on theme
 */
function updateSubmitButtonStyle(theme) {
    const submitBtn = document.getElementById('submitBtn');
    if (!submitBtn) return;
    
    // Remove existing theme classes
    submitBtn.classList.remove('btn-primary', 'btn-dark', 'btn-gradient', 'btn-minimal');
    
    // Add theme-specific class
    switch(theme) {
        case 'modern-blue':
            submitBtn.classList.add('btn-primary');
            break;
        case 'elegant-dark':
            submitBtn.classList.add('btn-dark');
            break;
        case 'vibrant-gradient':
            submitBtn.classList.add('btn-gradient');
            break;
        case 'clean-minimal':
        default:
            submitBtn.classList.add('btn-primary');
            break;
    }
}

/**
 * Update layout description
 */
function updateLayoutDescription() {
    const selectedLayout = document.querySelector('.layout-option.selected');
    if (!selectedLayout) return;
    
    const layout = selectedLayout.dataset.layout;
    const descriptions = {
        'balanced': 'Perfect balance of text and visuals for comprehensive presentations',
        'text-heavy': 'Detailed content focus with extensive information per slide',
        'visual-heavy': 'Emphasis on charts, graphs, and visual storytelling',
        'minimal': 'Clean, simple design with key messages only'
    };
    
    // Show description if tooltip or info area exists
    const description = descriptions[layout];
    if (description && window.AppUtils && window.AppUtils.showToast) {
        window.AppUtils.showToast(`Layout: ${description}`, 'info', 3000);
    }
}

/**
 * Update font preview
 */
function updateFontPreview() {
    const selectedFont = document.querySelector('.font-preview.selected');
    if (!selectedFont) return;
    
    const font = selectedFont.dataset.font;
    // Could update preview text with selected font
    console.log(`Font selected: ${font}`);
}

/**
 * Update color preview
 */
function updateColorPreview(type, color) {
    console.log(`${type} color updated to: ${color}`);
    // Could update preview elements with new colors
}

/**
 * Update advanced option preview
 */
function updateAdvancedOptionPreview(option, enabled) {
    console.log(`${option} ${enabled ? 'enabled' : 'disabled'}`);
}

/**
 * Update animation preview
 */
function updateAnimationPreview(level) {
    console.log(`Animation level set to: ${level}`);
}

/**
 * Validate hex color format
 */
function isValidHexColor(color) {
    const hexColorRegex = /^#([A-Fa-f0-9]{6}|[A-Fa-f0-9]{3})$/;
    return hexColorRegex.test(color);
}

/**
 * Show design-related errors
 */
function showDesignError(message) {
    if (window.AppUtils && window.AppUtils.showToast) {
        window.AppUtils.showToast(message, 'danger');
    } else {
        console.error(message);
    }
}

/**
 * Update submit button state based on form validity
 */
function updateSubmitButtonState() {
    const submitBtn = document.getElementById('submitBtn');
    const titleInput = document.getElementById('title');
    const promptInput = document.getElementById('prompt');
    
    if (!submitBtn || !titleInput || !promptInput) return;
    
    const isBasicValid = titleInput.value.trim().length >= 3 && 
                        promptInput.value.trim().length >= 10;
    
    if (isBasicValid) {
        submitBtn.disabled = false;
        submitBtn.classList.remove('btn-secondary');
        submitBtn.classList.add('btn-primary');
    } else {
        submitBtn.disabled = true;
        submitBtn.classList.remove('btn-primary');
        submitBtn.classList.add('btn-secondary');
    }
}

/**
 * Enhanced presentation refresh with design information
 */
function refreshPresentations(silent = false) {
    if (!silent && window.AppUtils && window.AppUtils.showToast) {
        window.AppUtils.showToast('Refreshing presentations...', 'info');
    }
    
    // Add a small delay to show the refresh action
    setTimeout(() => {
        location.reload();
    }, silent ? 0 : 1000);
}

/**
 * Enhanced download tracking with design options
 */
function trackDownload(presentationId) {
    console.log(`Download started for enhanced presentation: ${presentationId}`);
    
    // Send enhanced analytics event
    if (typeof gtag !== 'undefined') {
        gtag('event', 'download', {
            'presentation_id': presentationId,
            'event_category': 'enhanced_presentation',
            'has_design_options': true
        });
    }
    
    // Custom analytics tracking
    if (window.analytics && typeof window.analytics.track === 'function') {
        window.analytics.track('Enhanced Presentation Downloaded', {
            presentationId: presentationId,
            timestamp: new Date().toISOString(),
            features: ['beautification', 'themes', 'layouts']
        });
    }
}

/**
 * Enhanced character counter with design context
 */
function initializeCharacterCounter() {
    const promptInput = document.getElementById('prompt');
    
    if (promptInput) {
        promptInput.addEventListener('input', function() {
            const count = this.value.length;
            const formText = this.parentElement.querySelector('.form-text');
            if (formText) {
                const designContext = getSelectedDesignContext();
                formText.innerHTML = `Be specific about your topic, audience, and key points. ${designContext} (${count} characters)`;
            }
        });
    }
}

/**
 * Get context message based on selected design options
 */
function getSelectedDesignContext() {
    const selectedTheme = document.querySelector('.theme-preview.selected');
    const selectedLayout = document.querySelector('.layout-option.selected');
    
    if (selectedTheme && selectedLayout) {
        const theme = selectedTheme.dataset.theme;
        const layout = selectedLayout.dataset.layout;
        
        const contexts = {
            'modern-blue': 'Focus on innovation and technology',
            'elegant-dark': 'Emphasize premium and executive content',
            'vibrant-gradient': 'Include engaging and creative elements',
            'clean-minimal': 'Keep content clear and concise'
        };
        
        return contexts[theme] || 'Consider your design theme';
    }
    
    return 'Design choices will influence content style';
}

/**
 * Setup enhanced global error handler
 */
function setupGlobalErrorHandler() {
    window.addEventListener('error', function(e) {
        console.error('Enhanced Dashboard JavaScript error:', e.error);
        if (window.AppUtils && window.AppUtils.showToast) {
            window.AppUtils.showToast('An unexpected error occurred. Please refresh the page.', 'danger');
        }
    });
}

/**
 * Initialize auto-refresh for processing presentations
 */
function initializeAutoRefresh() {
    const processingItems = document.querySelectorAll('.badge.bg-info, .badge.bg-warning');
    
    if (processingItems.length > 0) {
        console.log(`Found ${processingItems.length} presentations in progress. Enhanced auto-refresh enabled.`);
        
        // Refresh every 30 seconds for enhanced presentations (may take longer)
        setInterval(() => {
            refreshPresentations(true);
        }, 30000);
    }
}

/**
 * Check presentation status via AJAX with enhanced information
 */
async function checkPresentationStatus(presentationId) {
    try {
        const response = await fetch(
            dashboardConfig.urls.status.replace('00000000-0000-0000-0000-000000000000', presentationId)
        );
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        return data;
    } catch (error) {
        console.error('Enhanced status check error:', error);
        return null;
    }
}

/**
 * Enhanced presentation status update
 */
function updatePresentationStatus(presentationId, statusData) {
    const presentationItem = document.querySelector(`[data-id="${presentationId}"]`);
    if (!presentationItem || !statusData) return;
    
    const statusElement = presentationItem.querySelector('.status-badge');
    if (!statusElement) return;
    
    // Update status badge with enhanced information
    switch (statusData.status) {
        case 'completed':
            statusElement.className = 'badge bg-success status-badge';
            statusElement.innerHTML = '<i class="fas fa-check me-1"></i>Ready';
            
            // Add enhanced download button
            const actionArea = presentationItem.querySelector('.text-end');
            if (actionArea && !actionArea.querySelector('.btn-primary')) {
                const downloadBtn = document.createElement('a');
                downloadBtn.href = statusData.download_url || '#';
                downloadBtn.className = 'btn btn-primary btn-sm shadow-hover';
                downloadBtn.onclick = () => trackDownload(presentationId);
                
                // Enhanced download button with theme info
                const themeInfo = statusData.theme ? ` (${getThemeName(statusData.theme)})` : '';
                downloadBtn.innerHTML = `<i class="fas fa-download me-1"></i>Download${themeInfo}`;
                downloadBtn.title = `Download enhanced presentation${themeInfo}`;
                
                actionArea.appendChild(downloadBtn);
            }
            break;
            
        case 'failed':
            statusElement.className = 'badge bg-danger status-badge';
            statusElement.innerHTML = '<i class="fas fa-times me-1"></i>Failed';
            break;
            
        case 'processing':
            statusElement.className = 'badge bg-info status-badge';
            statusElement.innerHTML = '<span class="loading-spinner me-1" style="width: 12px; height: 12px;"></span>Processing';
            break;
            
        default:
            break;
    }
}

/**
 * Batch check status for all processing presentations
 */
async function checkAllProcessingPresentations() {
    const processingItems = document.querySelectorAll('[data-id]');
    
    for (const item of processingItems) {
        const presentationId = item.getAttribute('data-id');
        const statusBadge = item.querySelector('.badge.bg-info, .badge.bg-warning');
        
        if (statusBadge) {
            const statusData = await checkPresentationStatus(presentationId);
            if (statusData) {
                updatePresentationStatus(presentationId, statusData);
            }
        }
    }
}

/**
 * Initialize enhanced dashboard configuration
 */
function initializeDashboardConfig(config) {
    dashboardConfig = { ...dashboardConfig, ...config };
    console.log('Enhanced Dashboard config initialized:', dashboardConfig);
}

/**
 * Enhanced retry presentation with design options preservation
 */
function retryPresentation(presentationId) {
    if (!confirm('Are you sure you want to retry generating this presentation with the same design options?')) {
        return;
    }
    
    if (window.AppUtils && window.AppUtils.showToast) {
        window.AppUtils.showToast('Enhanced retry functionality coming soon!', 'info');
    }
    
    console.log(`Enhanced retry requested for presentation: ${presentationId}`);
}

// Export enhanced functions for global access
window.EnhancedDashboardJS = {
    refreshPresentations,
    trackDownload,
    retryPresentation,
    checkPresentationStatus,
    updatePresentationStatus,
    initializeDashboardConfig,
    collectDesignOptions,
    validateEnhancedForm
};

// For backwards compatibility, expose functions globally
window.refreshPresentations = refreshPresentations;
window.trackDownload = trackDownload;
window.retryPresentation = retryPresentation;
window.selectTheme = function(element) {
    document.querySelectorAll('.theme-preview').forEach(el => el.classList.remove('selected'));
    element.classList.add('selected');
    document.getElementById('design_theme').value = element.dataset.theme;
};
window.selectLayout = function(element) {
    document.querySelectorAll('.layout-option').forEach(el => el.classList.remove('selected'));
    element.classList.add('selected');
    document.getElementById('layout_style').value = element.dataset.layout;
};
window.selectFont = function(element) {
    document.querySelectorAll('.font-preview').forEach(el => el.classList.remove('selected'));
    element.classList.add('selected');
    document.getElementById('font_style').value = element.dataset.font;
};