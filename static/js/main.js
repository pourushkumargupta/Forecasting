// Main JavaScript functionality
class PowerTradingApp {
    constructor() {
        this.apiBase = '/api';
        this.charts = {};
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.updateTimestamp();
        this.initTheme();
        setInterval(() => this.updateTimestamp(), 60000); // Update every minute
        
        // Initialize global data processing timer (runs every 15 minutes regardless of tab)
        this.initGlobalDataProcessingTimer();
    }

    setupEventListeners() {
        // Global error handling
        window.addEventListener('unhandledrejection', (event) => {
            console.error('Unhandled promise rejection:', event.reason);
            this.showNotification('error', 'An error occurred. Please try again.');
        });

        // Theme toggle functionality
        const themeToggle = document.getElementById('themeToggle');
        if (themeToggle) {
            themeToggle.addEventListener('click', () => this.toggleTheme());
        }

        // Password toggle functionality
        const passwordToggle = document.getElementById('passwordToggle');
        if (passwordToggle) {
            passwordToggle.addEventListener('click', () => this.togglePasswordVisibility());
        }
    }

    async apiCall(endpoint, method = 'GET', data = null) {
        try {
            const config = {
                method,
                headers: {
                    'Content-Type': 'application/json',
                }
            };

            if (data) {
                config.body = JSON.stringify(data);
            }

            const response = await fetch(`${this.apiBase}${endpoint}`, config);
            
            if (response.status === 401) {
                window.location.href = '/login';
                return null;
            }

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const responseText = await response.text();
            try {
                return JSON.parse(responseText);
            } catch (jsonError) {
                console.error('JSON Parse Error:', jsonError);
                console.error('Raw response:', responseText);
                this.showNotification('error', 'Invalid server response format');
                return null;
            }
        } catch (error) {
            console.error('API call failed:', error);
            this.showNotification('error', 'Failed to fetch data. Please try again.');
            return null;
        }
    }

    formatNumber(num, decimals = 2) {
        if (num === null || num === undefined || isNaN(num)) return '--';
        return new Intl.NumberFormat('en-IN', {
            minimumFractionDigits: decimals,
            maximumFractionDigits: decimals
        }).format(num);
    }

    formatCurrency(num, currency = 'INR') {
        if (num === null || num === undefined || isNaN(num)) return '--';
        return new Intl.NumberFormat('en-IN', {
            style: 'currency',
            currency: currency,
            minimumFractionDigits: 0,
            maximumFractionDigits: 0
        }).format(num);
    }

    formatPercentage(num, decimals = 2) {
        if (num === null || num === undefined || isNaN(num)) return '--';
        return `${this.formatNumber(num, decimals)}%`;
    }

    formatNumberWithK(num) {
        if (num === null || num === undefined || isNaN(num)) return '0';
        if (num >= 1000) {
            return (num / 1000).toFixed(1) + 'k';
        }
        return num.toFixed(0);
    }

    getChangeIcon(value) {
        if (value === null || value === undefined || value === 0) return '';
        return value > 0 ? '<i class="fas fa-arrow-up"></i>' : '<i class="fas fa-arrow-down"></i>';
    }

    getChangeClass(value) {
        if (value === null || value === undefined || value === 0) return '';
        return value > 0 ? 'positive' : 'negative';
    }

    showNotification(type, message) {
        // Create notification element
        const notification = document.createElement('div');
        notification.className = `alert alert-${type === 'error' ? 'danger' : type} alert-dismissible fade show notification`;
        notification.style.cssText = `
            position: fixed;
            top: 20px;
            right: 20px;
            z-index: 9999;
            min-width: 300px;
            animation: slideIn 0.3s ease;
        `;
        
        notification.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        document.body.appendChild(notification);

        // Auto remove after 5 seconds
        setTimeout(() => {
            if (notification.parentNode) {
                notification.remove();
            }
        }, 5000);
    }

    updateTimestamp() {
        const elements = document.querySelectorAll('#lastUpdate');
        const now = new Date().toLocaleString('en-IN', {
            timeZone: 'Asia/Kolkata',
            year: 'numeric',
            month: 'short',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        });
        
        elements.forEach(el => {
            el.textContent = now;
        });
    }

    createKPICard(title, value, icon, changeValue = null, unit = '', timeBlock = null, description = '') {
        const changeHtml = changeValue !== null ? `
            <span class="kpi-change ${this.getChangeClass(changeValue)}">
                ${this.getChangeIcon(changeValue)} ${this.formatPercentage(Math.abs(changeValue))}
            </span>
        ` : '';
        
        const timeBlockHtml = timeBlock ? `<span class="kpi-time-block">${timeBlock}</span>` : '';
        const descriptionHtml = description ? `<div class="kpi-tooltip" title="${description}"><i class="fas fa-info-circle"></i></div>` : '';

        return `
            <div class="col-lg-3 col-md-6 mb-3">
                <div class="card kpi-card">
                    <div class="card-body">
                        <div class="kpi-content">
                            <div class="kpi-icon">
                                <i class="${icon}"></i>
                            </div>
                            <div class="kpi-details">
                                <h3>${this.formatNumber(value)}${unit}</h3>
                                <p>${title} ${timeBlockHtml}</p>
                                ${changeHtml}
                            </div>
                        </div>
                        ${descriptionHtml}
                    </div>
                </div>
            </div>
        `;
    }

    createChart(containerId, traces, layout = null) {
        const container = document.getElementById(containerId);
        if (!container) {
            console.error('Container not found:', containerId);
            return false;
        }

        // Clear loading state by clearing innerHTML
        container.innerHTML = '';
        container.classList.remove('loading');

        const isDark = document.documentElement.getAttribute('data-theme') === 'dark';
        
        // Default layout with theme-aware colors
        const defaultLayout = {
            autosize: true,
            margin: { l: 50, r: 50, t: 50, b: 50 },
            plot_bgcolor: isDark ? '#1e293b' : 'transparent',
            paper_bgcolor: isDark ? '#1e293b' : 'transparent',
            font: {
                color: isDark ? '#f1f5f9' : '#374151',
                size: 12
            },
            xaxis: {
                gridcolor: isDark ? '#334155' : '#e5e7eb',
                linecolor: isDark ? '#334155' : '#e5e7eb',
                color: isDark ? '#f1f5f9' : '#374151',
                title: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            },
            yaxis: {
                gridcolor: isDark ? '#334155' : '#e5e7eb',
                linecolor: isDark ? '#334155' : '#e5e7eb',
                color: isDark ? '#f1f5f9' : '#374151',
                title: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            },
            legend: {
                font: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            },
            hovermode: 'x unified',
            hoverlabel: {
                bgcolor: isDark ? '#1e293b' : 'white',
                bordercolor: isDark ? '#334155' : '#e5e7eb',
                font: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            }
        };

        // Merge with provided layout
        const finalLayout = layout ? { ...defaultLayout, ...layout } : defaultLayout;

        const config = {
            responsive: true,
            displayModeBar: false
        };

        try {
            Plotly.newPlot(containerId, traces, finalLayout, config);
            this.charts[containerId] = true;
            return true;
        } catch (error) {
            console.error('Chart creation failed:', error);
            container.innerHTML = '<div class="text-center text-muted p-4">Chart could not be loaded</div>';
            return false;
        }
    }

    // Legacy method for backward compatibility
    createChartLegacy(containerId, data, type = 'line') {
        return this.createChart(containerId, data);
    }


    showLoading(containerId) {
        const container = document.getElementById(containerId);
        if (container) {
            // Clear any existing content and add loading state
            container.innerHTML = `
                <div class="d-flex justify-content-center align-items-center" style="height: 400px;">
                    <div class="text-center">
                        <div class="spinner-border text-primary mb-2" role="status" style="width: 2rem; height: 2rem;">
                            <span class="visually-hidden">Loading...</span>
                        </div>
                        <p class="text-muted mb-0">Loading data...</p>
                    </div>
                </div>
            `;
            container.classList.add('loading');
        }
    }

    // Theme management
    initTheme() {
        const savedTheme = localStorage.getItem('theme') || 'light';
        this.setTheme(savedTheme);
        
        // Update all existing charts with the current theme
        setTimeout(() => {
            this.updateAllChartThemes(savedTheme);
        }, 100);
    }

    setTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        localStorage.setItem('theme', theme);
        
        // Update all charts with new theme
        this.updateAllChartThemes(theme);
    }

    toggleTheme() {
        const currentTheme = document.documentElement.getAttribute('data-theme') || 'light';
        const newTheme = currentTheme === 'light' ? 'dark' : 'light';
        this.setTheme(newTheme);
    }

    togglePasswordVisibility() {
        const passwordInput = document.getElementById('password');
        const passwordIcon = document.getElementById('passwordIcon');
        
        if (passwordInput && passwordIcon) {
            if (passwordInput.type === 'password') {
                passwordInput.type = 'text';
                passwordIcon.classList.remove('fa-eye');
                passwordIcon.classList.add('fa-eye-slash');
            } else {
                passwordInput.type = 'password';
                passwordIcon.classList.remove('fa-eye-slash');
                passwordIcon.classList.add('fa-eye');
            }
        }
    }

    updateAllChartThemes(theme) {
        const isDark = theme === 'dark';
        
        // Update all existing charts
        if (this.charts) {
            Object.keys(this.charts).forEach(chartId => {
                if (this.charts[chartId]) {
                    this.updateChartTheme(chartId, theme);
                }
            });
        }
        
        // Also update any Plotly charts that might not be tracked
        const plotlyCharts = document.querySelectorAll('.js-plotly-plot');
        plotlyCharts.forEach(chart => {
            const chartId = chart.id;
            if (chartId) {
                this.updateChartTheme(chartId, theme);
            }
        });
    }

    updateChartTheme(chartId, theme) {
        const container = document.getElementById(chartId);
        if (!container) return;

        const isDark = theme === 'dark';
        const update = {
            'plot_bgcolor': isDark ? '#1e293b' : 'transparent',
            'paper_bgcolor': isDark ? '#1e293b' : 'transparent',
            'font': { 
                color: isDark ? '#f1f5f9' : '#374151',
                size: 12 
            },
            'xaxis': {
                gridcolor: isDark ? '#334155' : '#e5e7eb',
                linecolor: isDark ? '#334155' : '#e5e7eb',
                color: isDark ? '#f1f5f9' : '#374151',
                title: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            },
            'yaxis': {
                gridcolor: isDark ? '#334155' : '#e5e7eb',
                linecolor: isDark ? '#334155' : '#e5e7eb',
                color: isDark ? '#f1f5f9' : '#374151',
                title: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            },
            'legend': {
                font: {
                    color: isDark ? '#f1f5f9' : '#374151'
                }
            }
        };

        try {
            Plotly.relayout(chartId, update);
        } catch (error) {
            console.log('Chart theme update failed for:', chartId, error);
        }
    }

    initGlobalDataProcessingTimer() {
        // Only initialize if not already running
        if (!window.globalDataProcessingTimer) {
            console.log('Initializing global data processing timer (15-minute intervals)...');
            
            window.globalDataProcessingTimer = setInterval(async () => {
                console.log('Global data processing timer triggered (15-minute interval)');
                
                // Check if we're on RTM page
                const isOnRTMPage = window.location.pathname === '/rtm';
                
                if (isOnRTMPage) {
                    // If on RTM page, trigger the RTM data processing
                    if (window.rtmAnalytics && window.rtmAnalytics.autoExecuteDataProcessing) {
                        console.log('Executing scheduled data processing (15-minute interval)');
                        await window.rtmAnalytics.autoExecuteDataProcessing();
                    }
                } else {
                    // If not on RTM page, just log that timer is running
                    console.log('Data processing timer running (not on RTM page)');
                }
            }, 15 * 60 * 1000); // 15 minutes
            
            // Log next scheduled time
            const nextDataProcessing = new Date(Date.now() + 15 * 60 * 1000);
            console.log(`Global data processing timer initialized. Next execution: ${nextDataProcessing.toLocaleTimeString()}`);
        }
    }

}

// Initialize the app
const app = new PowerTradingApp();

// Make app globally available
window.PowerTradingApp = app;
