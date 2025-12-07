// DAM Old JavaScript functionality
class DAMOldDashboard {
    constructor() {
        this.apiBase = '/dam-old';
        this.charts = {};
        this.refreshInterval = null;
        this.app = window.PowerTradingApp;
        this.init();
    }

    init() {
        this.setupEventListeners();
        this.loadInitialData();
        this.startAutoRefresh();
    }

    setupEventListeners() {
        // Time range selector
        const timeRange = document.getElementById('timeRange');
        if (timeRange) {
            timeRange.addEventListener('change', () => this.loadHistoricalData());
        }

        // Refresh forecast button
        const refreshBtn = document.getElementById('refreshForecast');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadForecastData());
        }

        // Refresh combined forecast button
        const refreshCombinedBtn = document.getElementById('refreshCombinedForecast');
        if (refreshCombinedBtn) {
            refreshCombinedBtn.addEventListener('click', () => this.loadCombinedForecastData());
        }
    }

    async loadInitialData() {
        await Promise.all([
            this.loadKPIData(),
            this.loadHistoricalData(),
            this.loadCombinedForecastData(),
            this.loadSegmentData()
        ]);
    }

    async loadKPIData() {
        try {
            const data = await this.app.apiCall(`${this.apiBase}/kpi`);
            if (data) {
                this.renderKPICards(data);
            }
        } catch (error) {
            console.error('Failed to load KPI data:', error);
            this.app.showNotification('error', 'Failed to load KPI data');
        }
    }

    renderKPICards(data) {
        const container = document.getElementById('kpi-cards');
        if (!container) return;

        const kpiItems = [
            {
                title: `MCP${data.current_mcp?.time_block ? ' (' + data.current_mcp.time_block + ')' : ''}`,
                value: data.current_mcp?.value || 0,
                unit: data.current_mcp?.unit || ' Rs/MWh',
                icon: 'fas fa-rupee-sign',
                change: data.current_mcp?.change || 0,
                description: data.current_mcp?.description || 'Current Market Clearing Price'
            },
            {
                title: `Bid Gap${data.bid_gap?.time_block ? ' (' + data.bid_gap.time_block + ')' : ''}`,
                value: data.bid_gap?.value || 0,
                unit: data.bid_gap?.unit || ' MW',
                icon: 'fas fa-exchange-alt',
                change: data.bid_gap?.change || 0,
                description: data.bid_gap?.description || 'Bid Gap (Purchase - Sell)'
            },
            {
                title: `Schedule Volume${data.final_schedule_volume?.time_block ? ' (' + data.final_schedule_volume.time_block + ')' : ''}`,
                value: data.final_schedule_volume?.value || 0,
                unit: data.final_schedule_volume?.unit || ' MW',
                icon: 'fas fa-layer-group',
                change: data.final_schedule_volume?.change || 0,
                description: data.final_schedule_volume?.description || 'Final Schedule Volume'
            },
            {
                title: `7-Day Avg MCP${data.avg_7d_mcp?.time_block ? ' (' + data.avg_7d_mcp.time_block + ')' : ''}`,
                value: data.avg_7d_mcp?.value || 0,
                unit: data.avg_7d_mcp?.unit || ' Rs/MWh',
                icon: 'fas fa-chart-line',
                change: data.avg_7d_mcp?.change || 0,
                description: data.avg_7d_mcp?.description || '7-Day Average MCP'
            },
            {
                title: `Purchase Bid${data.purchase_bid_volume?.time_block ? ' (' + data.purchase_bid_volume.time_block + ')' : ''}`,
                value: data.purchase_bid_volume?.value || 0,
                unit: data.purchase_bid_volume?.unit || ' MW',
                icon: 'fas fa-arrow-up',
                change: data.purchase_bid_volume?.change || 0,
                description: data.purchase_bid_volume?.description || 'Purchase Bid Volume'
            },
            {
                title: `Sell Bid${data.sell_bid_volume?.time_block ? ' (' + data.sell_bid_volume.time_block + ')' : ''}`,
                value: data.sell_bid_volume?.value || 0,
                unit: data.sell_bid_volume?.unit || ' MW',
                icon: 'fas fa-arrow-down',
                change: data.sell_bid_volume?.change || 0,
                description: data.sell_bid_volume?.description || 'Sell Bid Volume'
            },
            {
                title: `Price Volatility${data.price_volatility?.time_block ? ' (' + data.price_volatility.time_block + ')' : ''}`,
                value: data.price_volatility?.value || 0,
                unit: data.price_volatility?.unit || ' Rs/MWh',
                icon: 'fas fa-chart-bar',
                change: data.price_volatility?.change || 0,
                description: data.price_volatility?.description || 'Price Volatility (24h)'
            }
        ];

        container.innerHTML = kpiItems.map(item => {
            const changeIcon = item.change > 0 ? 'fas fa-arrow-up' : item.change < 0 ? 'fas fa-arrow-down' : '';
            const changeClass = item.change > 0 ? 'positive' : item.change < 0 ? 'negative' : '';
            const changeText = item.change !== 0 ? `${item.change > 0 ? '+' : ''}${item.change}%` : '';
            
            return `
                <div class="col-lg-2 col-md-6 mb-3">
                    <div class="kpi-card">
                        <div class="kpi-content">
                            <div class="kpi-icon">
                                <i class="${item.icon}"></i>
                            </div>
                            <div class="kpi-details">
                                <h3>${this.app.formatNumber(item.value)}${item.unit}</h3>
                                <p>${item.title}</p>
                                ${changeText ? `<div class="kpi-change ${changeClass}">
                                    <i class="${changeIcon}"></i> ${changeText}
                                </div>` : ''}
                            </div>
                        </div>
                        <div class="kpi-tooltip" title="${item.description}">
                            <i class="fas fa-info-circle"></i>
                        </div>
                    </div>
                </div>
            `;
        }).join('');
    }

    async loadHistoricalData() {
        const uiTimeRange = document.getElementById('timeRange')?.value || 7;
        
        // Map UI time ranges to backend values
        const timeRangeMap = {
            '1': 2,   // 24H -> 2D
            '3': 4,   // 3D -> 4D
            '7': 8,   // 7D -> 8D
            '30': 32  // 30D -> 32D
        };
        
        const backendTimeRange = timeRangeMap[uiTimeRange] || uiTimeRange;
        console.log(`UI time range: ${uiTimeRange}, Backend time range: ${backendTimeRange}`);
        
        try {
            this.app.showLoading('mcpChart');
            
            // Use the correct historical endpoint
            const data = await this.app.apiCall(`${this.apiBase}/historical?days=${backendTimeRange}`);
            if (data && data.length > 0) {
                this.renderMCPChart(data);
            } else {
                console.log('No historical data returned');
                document.getElementById('mcpChart').innerHTML = '<div class="no-data">No data available</div>';
            }
        } catch (error) {
            console.error('Failed to load historical data:', error);
            this.app.showNotification('error', 'Failed to load historical data');
        }
    }

    renderMCPChart(data) {
        console.log('=== RENDER MCP CHART FROM SCRATCH ===');
        console.log('Input data length:', data.length);
        console.log('Sample data:', data.slice(0, 3));
        
        if (data.length === 0) {
            console.warn('No data available for plotting');
            return;
        }
        
        // Extract and validate data
        const validData = data.filter(d => {
            return d.timestamp && 
                   typeof d.mcp === 'number' && !isNaN(d.mcp) &&
                   typeof d.purchase_bid === 'number' && !isNaN(d.purchase_bid) &&
                   typeof d.sell_bid === 'number' && !isNaN(d.sell_bid);
        });
        
        console.log('Valid data length:', validData.length);
        
        if (validData.length === 0) {
            console.warn('No valid data after filtering');
            return;
        }
        
        // Create simple traces with proper date handling
        const traces = [
            {
                x: validData.map(d => d.timestamp),
                y: validData.map(d => d.mcp),
                type: 'scatter',
                mode: 'lines',
                name: 'MCP',
                line: { color: '#1e3a8a', width: 2 }
            },
            {
                x: validData.map(d => d.timestamp),
                y: validData.map(d => d.purchase_bid),
                type: 'scatter',
                mode: 'lines',
                name: 'Purchase Bid',
                line: { color: '#10b981', width: 1 },
                yaxis: 'y2'
            },
            {
                x: validData.map(d => d.timestamp),
                y: validData.map(d => d.sell_bid),
                type: 'scatter',
                mode: 'lines',
                name: 'Sell Bid',
                line: { color: '#ef4444', width: 1 },
                yaxis: 'y2'
            }
        ];
        
        console.log('Traces created:', traces.length);
        console.log('Sample x values:', traces[0].x.slice(0, 5));
        console.log('Sample y values (MCP):', traces[0].y.slice(0, 5));
        
        // Layout with better y-axis formatting to prevent overlapping
        const layout = {
            // title: 'DAM Market Clearing Price Trend',
            xaxis: { 
                title: 'Time',
                type: 'date',
                tickformat: '%b %d %H:%M',  // Shows "Aug 05 00:00" format
                tickmode: 'auto',
                nticks: 8,
                tickangle: 0
            },
            yaxis: { 
                title: 'MCP (Rs/MWh)',
                side: 'left',
                tickformat: ',.0f',
                separatethousands: true,
                tickmode: 'auto',
                nticks: 5,
                tickangle: 0
            },
            yaxis2: {
                title: 'Bid Volume (MW)',
                side: 'right',
                overlaying: 'y',
                tickformat: ',.0f',
                separatethousands: true,
                tickmode: 'auto',
                nticks: 5,
                tickangle: 0
            },
            hovermode: 'x unified',
            legend: { 
                orientation: 'h', 
                y: -0.2,
                
            },
            margin: { l: 80, r: 80, t: 20, b: 80 }
        };
        
        console.log('Layout created, calling createChart...');
        
        try {
            this.app.createChart('mcpChart', traces, layout);
            console.log('Chart created successfully');
        } catch (error) {
            console.error('Error creating chart:', error);
        }
    }



    async loadCombinedForecastData() {
        try {
            this.app.showLoading('combinedForecastChart');
            
            const data = await this.app.apiCall(`${this.apiBase}/combined-forecast`);
            console.log('Received combined forecast data:', data);
            
            if (data && data.combined_data) {
                console.log('Combined data length:', data.combined_data.length);
                this.renderCombinedForecastChart(data.combined_data);
                
                // Update MAPE display
                const mapeDisplay = document.getElementById('combinedMapeDisplay');
                if (mapeDisplay && data.mape !== null) {
                    mapeDisplay.textContent = `MAPE: ${this.app.formatNumber(data.mape, 1)}%`;
                }
            } else {
                console.error('No combined_data in response:', data);
                this.app.showNotification('error', 'No data received from server');
            }
        } catch (error) {
            console.error('Failed to load combined forecast data:', error);
            this.app.showNotification('error', 'Failed to load combined forecast data');
        }
    }

    renderCombinedForecastChart(combinedData) {
        console.log('Rendering combined forecast chart with data:', combinedData);
        
        // Separate prediction and forecast data
        const predictionData = combinedData.filter(d => d.Type === 'Prediction');
        const forecastData = combinedData.filter(d => d.Type === 'Forecast');
        
        console.log('Prediction data count:', predictionData.length);
        console.log('Forecast data count:', forecastData.length);
        
        const traces = [];
        
        // === Prediction traces ===
        if (predictionData.length > 0) {
            traces.push({
                x: predictionData.map(d => new Date(d.Datetime)),
                y: predictionData.map(d => d.Actual_MCP),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Actual MCP',
                line: { color: '#1e3a8a', width: 3 },
                marker: { size: 5, color: '#1e3a8a' }
            });
            
            traces.push({
                x: predictionData.map(d => new Date(d.Datetime)),
                y: predictionData.map(d => d.Predicted_MCP),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Predicted MCP',
                line: { color: '#ef4444', width: 3, dash: 'dash' },
                marker: { size: 5, color: '#ef4444' }
            });
        }
        
        // === Forecast traces ===
        if (forecastData.length > 0) {
            traces.push({
                x: forecastData.map(d => new Date(d.Datetime)),
                y: forecastData.map(d => d.Predicted_MCP),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Forecasted MCP',
                line: { color: '#059669', width: 3, dash: 'dot' },
                marker: { size: 5, color: '#059669' }
            });
        }
    
        // === Vertical separator ===
        const shapes = [];
        if (predictionData.length > 0 && forecastData.length > 0) {
            const separatorTime = new Date(predictionData[predictionData.length - 1].Datetime);
            shapes.push({
                type: 'line',
                x0: separatorTime,
                x1: separatorTime,
                y0: 0,
                y1: 1,
                yref: 'paper',
                line: {
                    color: '#6b7280',
                    width: 2,
                    dash: 'dot'
                }
            });
            console.log('Separator line at:', separatorTime);
        }
        
        // === Layout with 2-hour interval HH:MM x-axis ===
        const layout = {
            xaxis: {
                title: 'Time',
                gridcolor: '#e5e7eb',
                type: 'date',
                tickformat: '%H:%M',          // Show only HH:MM
                hoverformat: '%b %d %Y %H:%M',
                dtick: 2 * 60 * 60 * 1000,    // 2 hours in ms
                tickangle: -30,
                ticklabelmode: 'instant'
            },
            yaxis: {
                title: 'MCP (Rs/MWh)',
                gridcolor: '#e5e7eb',
                rangemode: 'tozero'
            },
            hovermode: 'x unified',
            legend: {
                orientation: 'h',
                y: -0.2,
            },
            margin: { l: 60, r: 30, t: 20, b: 70 },
            shapes: shapes,
            annotations: []
        };
    
        // === Annotations for Today vs Tomorrow ===
        if (predictionData.length > 0) {
            layout.annotations.push({
                x: new Date(predictionData[Math.floor(predictionData.length / 2)].Datetime),
                y: 1,
                yref: 'paper',
                text: 'FORECAST<br>(Today)',
                showarrow: false,
                font: { size: 12, color: '#374151' },
                bgcolor: 'rgba(59, 130, 246, 0.1)',
                bordercolor: '#3b82f6',
                borderwidth: 1
            });
        }
    
        if (forecastData.length > 0) {
            layout.annotations.push({
                x: new Date(forecastData[Math.floor(forecastData.length / 2)].Datetime),
                y: 1,
                yref: 'paper',
                text: 'FORECAST<br>(Tomorrow)',
                showarrow: false,
                font: { size: 12, color: '#374151' },
                bgcolor: 'rgba(16, 185, 129, 0.1)',
                bordercolor: '#10b981',
                borderwidth: 1
            });
        }
    
        try {
            console.log('Creating chart with traces:', traces);
            this.app.createChart('combinedForecastChart', traces, layout);
        } catch (error) {
            console.error('Error creating combined forecast chart:', error);
            this.app.showNotification('error', 'Failed to create combined forecast chart');
        }
    }


    async loadSegmentData() {
        try {
            const data = await this.app.apiCall(`${this.apiBase}/segments`);
            if (data) {
                this.renderSegmentStats(data);
                this.renderSegmentChart(data);
            }
        } catch (error) {
            console.error('Failed to load segment data:', error);
            this.app.showNotification('error', 'Failed to load segment data');
        }
    }

    renderSegmentStats(data) {
        const container = document.getElementById('segmentStats');
        if (!container) return;

        const segments = Object.keys(data);
        let html = '<div class="segment-stats">';

        segments.forEach(segment => {
            const stats = data[segment];
            html += `
                <div class="segment-item">
                    <div class="segment-header">
                        <h6><i class="fas fa-clock"></i> ${segment}</h6>
                    </div>
                    <div class="segment-stats-grid">
                        <div class="stat-item">
                            <span class="stat-label">Avg MCP</span>
                            <span class="stat-value">${this.app.formatNumber(stats['Avg MCP'], 2)} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Max MCP</span>
                            <span class="stat-value">${this.app.formatNumber(stats['Max MCP'], 2)} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Min MCP</span>
                            <span class="stat-value">${this.app.formatNumber(stats['Min MCP'], 2)} Rs/MWh</span>
                        </div>
                    </div>
                </div>
            `;
        });

        html += '</div>';
        container.innerHTML = html;
    }

    renderSegmentChart(data) {
        const segments = Object.keys(data);
        const avgMCP = segments.map(segment => data[segment]['Avg MCP'] || 0);
        const maxMCP = segments.map(segment => data[segment]['Max MCP'] || 0);
        const minMCP = segments.map(segment => data[segment]['Min MCP'] || 0);

        const traces = [
            {
                x: segments,
                y: avgMCP,
                type: 'bar',
                name: 'Avg MCP',
                marker: { color: '#1e3a8a' }
            },
            {
                x: segments,
                y: maxMCP,
                type: 'bar',
                name: 'Max MCP',
                marker: { color: '#10b981' }
            },
            {
                x: segments,
                y: minMCP,
                type: 'bar',
                name: 'Min MCP',
                marker: { color: '#ef4444' }
            }
        ];

        this.app.createChart('segmentChart', traces, 'bar');
    }



    startAutoRefresh() {
        // Refresh data every 5 minutes
        this.refreshInterval = setInterval(() => {
            this.loadKPIData();
            // Only refresh historical data if it's showing recent data
            const timeRange = document.getElementById('timeRange')?.value || 7;
            if (timeRange <= 7) {
                this.loadHistoricalData();
            }
        }, 5 * 60 * 1000);
    }

    destroy() {
        if (this.refreshInterval) {
            clearInterval(this.refreshInterval);
        }
    }
}

// Initialize the DAM Old dashboard when the page loads
document.addEventListener('DOMContentLoaded', function() {
    window.damOldDashboard = new DAMOldDashboard();
});

// Clean up when leaving the page
window.addEventListener('beforeunload', function() {
    if (window.damOldDashboard) {
        window.damOldDashboard.destroy();
    }
});