// DAM Old JavaScript functionality
class DAMOldDashboard {
    constructor() {
        this.apiBase = '/dam-old';
        this.charts = {};
        this.refreshInterval = null;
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
            const data = await window.PowerTradingApp.apiCall(`${this.apiBase}/kpi`);
            if (data) {
                this.renderKPICards(data);
            }
        } catch (error) {
            console.error('Failed to load KPI data:', error);
            window.PowerTradingApp.showNotification('error', 'Failed to load KPI data');
        }
    }

    renderKPICards(data) {
        const container = document.getElementById('kpi-cards');
        if (!container) return;

        const kpiItems = [
            {
                title: 'Current MCP',
                value: data.current_mcp?.value || 0,
                unit: data.current_mcp?.unit || ' Rs/MWh',
                icon: 'fas fa-rupee-sign',
                change: data.current_mcp?.change || 0,
                description: data.current_mcp?.description || 'Current Market Clearing Price'
            },
            {
                title: '7-Day Avg MCP',
                value: data.avg_7d_mcp?.value || 0,
                unit: data.avg_7d_mcp?.unit || ' Rs/MWh',
                icon: 'fas fa-chart-line',
                change: data.avg_7d_mcp?.change || 0,
                description: data.avg_7d_mcp?.description || '7-Day Average MCP'
            },
            {
                title: 'Bid Gap',
                value: data.bid_gap?.value || 0,
                unit: data.bid_gap?.unit || ' MW',
                icon: 'fas fa-exchange-alt',
                change: data.bid_gap?.change || 0,
                description: data.bid_gap?.description || 'Bid-Ask Spread'
            },
            {
                title: 'Volume Ratio',
                value: data.volume_ratio?.value || 0,
                unit: data.volume_ratio?.unit || '',
                icon: 'fas fa-balance-scale',
                change: data.volume_ratio?.change || 0,
                description: data.volume_ratio?.description || 'Purchase/Sell Volume Ratio'
            },
            {
                title: 'Price Volatility',
                value: data.price_volatility?.value || 0,
                unit: data.price_volatility?.unit || ' Rs/MWh',
                icon: 'fas fa-chart-bar',
                change: data.price_volatility?.change || 0,
                description: data.price_volatility?.description || '24h Price Volatility'
            },
            {
                title: 'Market Efficiency',
                value: data.market_efficiency?.value || 0,
                unit: data.market_efficiency?.unit || ' %',
                icon: 'fas fa-percentage',
                change: data.market_efficiency?.change || 0,
                description: data.market_efficiency?.description || 'Bid-Ask Spread % of MCP'
            },
            {
                title: 'Trading Activity',
                value: data.trading_activity?.value || 0,
                unit: data.trading_activity?.unit || ' MW',
                icon: 'fas fa-chart-area',
                change: data.trading_activity?.change || 0,
                description: data.trading_activity?.description || 'Average Bid Volume'
            },
            {
                title: 'Market Depth',
                value: data.market_depth?.value || 0,
                unit: data.market_depth?.unit || ' MW',
                icon: 'fas fa-layer-group',
                change: data.market_depth?.change || 0,
                description: data.market_depth?.description || 'Total Market Depth'
            },
            {
                title: 'Price Trend',
                value: data.price_trend?.value || 0,
                unit: data.price_trend?.unit || ' %',
                icon: 'fas fa-trending-up',
                change: data.price_trend?.change || 0,
                description: data.price_trend?.description || '30d Price Trend vs MA'
            },
            {
                title: 'Bid Imbalance',
                value: data.bid_imbalance?.value || 0,
                unit: data.bid_imbalance?.unit || ' %',
                icon: 'fas fa-unbalance-scale',
                change: data.bid_imbalance?.change || 0,
                description: data.bid_imbalance?.description || 'Bid Imbalance (Purchase-Sell)'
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
                                <h3>${window.PowerTradingApp.formatNumber(item.value)}${item.unit}</h3>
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
            window.PowerTradingApp.showLoading('mcpChart');
            
            // Use the new clean historical endpoint for plotting
            const data = await window.PowerTradingApp.apiCall(`${this.apiBase}/historical-plot?days=${backendTimeRange}`);
            if (data && data.length > 0) {
                this.renderMCPChart(data);
            }
        } catch (error) {
            console.error('Failed to load historical data:', error);
            window.PowerTradingApp.showNotification('error', 'Failed to load historical data');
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
            window.PowerTradingApp.createChart('mcpChart', traces, layout);
            console.log('Chart created successfully');
        } catch (error) {
            console.error('Error creating chart:', error);
        }
    }



    async loadCombinedForecastData() {
        try {
            window.PowerTradingApp.showLoading('combinedForecastChart');
            
            const data = await window.PowerTradingApp.apiCall(`${this.apiBase}/combined-forecast`);
            console.log('Received combined forecast data:', data);
            
            if (data && data.combined_data) {
                console.log('Combined data length:', data.combined_data.length);
                this.renderCombinedForecastChart(data.combined_data);
                
                // Update MAPE display
                const mapeDisplay = document.getElementById('combinedMapeDisplay');
                if (mapeDisplay && data.mape !== null) {
                    mapeDisplay.textContent = `MAPE: ${window.PowerTradingApp.formatNumber(data.mape, 1)}%`;
                }
            } else {
                console.error('No combined_data in response:', data);
                window.PowerTradingApp.showNotification('error', 'No data received from server');
            }
        } catch (error) {
            console.error('Failed to load combined forecast data:', error);
            window.PowerTradingApp.showNotification('error', 'Failed to load combined forecast data');
        }
    }

    renderCombinedForecastChart(combinedData) {
        console.log('Rendering combined forecast chart with data:', combinedData);
        
        // Separate prediction and forecast data
        const predictionData = combinedData.filter(d => d.Type === 'Prediction');
        const forecastData = combinedData.filter(d => d.Type === 'Forecast');
        
        console.log('Prediction data count:', predictionData.length);
        console.log('Forecast data count:', forecastData.length);
        
        // Create a continuous timeline with proper time formatting
        const allData = [...predictionData, ...forecastData];
        const allTimestamps = allData.map((d, index) => {
            const date = new Date(d.Datetime);
            const time = date.toLocaleTimeString('en-US', { 
                hour: '2-digit', 
                minute: '2-digit',
                hour12: false 
            });
            
            // Add day indicator for forecast data (after prediction data)
            if (index >= predictionData.length) {
                const day = date.getDate();
                return `${day}/${time}`;
            }
            return time;
        });
        
        console.log('All timestamps:', allTimestamps);
        console.log('Prediction count:', predictionData.length);
        console.log('Forecast count:', forecastData.length);

        const traces = [];
        
        // Add prediction traces
        if (predictionData.length > 0) {
            console.log('Prediction data sample:', predictionData.slice(0, 3));
            console.log('Actual MCP values:', predictionData.map(d => d.Actual_MCP).slice(0, 5));
            console.log('Predicted MCP values:', predictionData.map(d => d.Predicted_MCP).slice(0, 5));
            
            traces.push({
                x: allTimestamps.slice(0, predictionData.length),
                y: predictionData.map(d => d.Actual_MCP),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Actual MCP',
                line: { color: '#1e3a8a', width: 3 },
                marker: { size: 5, color: '#1e3a8a' }
            });
            
            traces.push({
                x: allTimestamps.slice(0, predictionData.length),
                y: predictionData.map(d => d.Predicted_MCP),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Forecasted MCP',
                line: { color: '#ef4444', width: 3, dash: 'dash' },
                marker: { size: 5, color: '#ef4444' }
            });
        }
        
        // Add forecast traces
        if (forecastData.length > 0) {
            console.log('Forecast data sample:', forecastData.slice(0, 3));
            console.log('Forecasted MCP values:', forecastData.map(d => d.Predicted_MCP).slice(0, 5));
            
            traces.push({
                x: allTimestamps.slice(predictionData.length),
                y: forecastData.map(d => d.Predicted_MCP),
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Forecasted MCP',
                line: { color: '#059669', width: 3, dash: 'dot' },
                marker: { size: 5, color: '#059669' }
            });
        }

        // Add a vertical line to separate prediction and forecast periods
        const shapes = [];
        if (predictionData.length > 0 && forecastData.length > 0) {
            const separatorIndex = predictionData.length - 1;
            const separatorTime = allTimestamps[separatorIndex];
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
            console.log('Separator line at index:', separatorIndex, 'time:', separatorTime);
        }
        
        const layout = {
            // title: {
            //     text: 'DAM MCP Prediction & Forecast (24 Hours)',
            //     font: { size: 18, color: '#374151' }
            // },
            xaxis: {
                title: 'Time',
                gridcolor: '#e5e7eb',
                type: 'category',
                tickangle: 0,
                tickmode: 'array',
                tickvals: allTimestamps.filter((_, i) => i % 8 === 0), // Show every 2 hours
                ticktext: allTimestamps.filter((_, i) => i % 8 === 0)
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
            annotations: [
                {
                    x: allTimestamps[Math.floor(predictionData.length / 2)],
                    y: 1,
                    yref: 'paper',
                    text: 'FORECAST<br>(Today)',
                    showarrow: false,
                    font: { size: 12, color: '#374151' },
                    bgcolor: 'rgba(59, 130, 246, 0.1)',
                    bordercolor: '#3b82f6',
                    borderwidth: 1
                },
                {
                    x: allTimestamps[predictionData.length + Math.floor(forecastData.length / 2)],
                    y: 1,
                    yref: 'paper',
                    text: 'FORECAST<br>(Tomorrow)',
                    showarrow: false,
                    font: { size: 12, color: '#374151' },
                    bgcolor: 'rgba(16, 185, 129, 0.1)',
                    bordercolor: '#10b981',
                    borderwidth: 1
                }
            ]
        };

        try {
            console.log('Creating chart with traces:', traces);
            console.log('Creating chart with layout:', layout);
            window.PowerTradingApp.createChart('combinedForecastChart', traces, layout);
        } catch (error) {
            console.error('Error creating combined forecast chart:', error);
            window.PowerTradingApp.showNotification('error', 'Failed to create combined forecast chart');
        }
    }

    async loadSegmentData() {
        try {
            const data = await window.PowerTradingApp.apiCall(`${this.apiBase}/segments`);
            if (data) {
                this.renderSegmentStats(data);
                this.renderSegmentChart(data);
            }
        } catch (error) {
            console.error('Failed to load segment data:', error);
            window.PowerTradingApp.showNotification('error', 'Failed to load segment data');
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
                            <span class="stat-value">${window.PowerTradingApp.formatNumber(stats['Avg MCP'], 2)} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Max MCP</span>
                            <span class="stat-value">${window.PowerTradingApp.formatNumber(stats['Max MCP'], 2)} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Min MCP</span>
                            <span class="stat-value">${window.PowerTradingApp.formatNumber(stats['Min MCP'], 2)} Rs/MWh</span>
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

        window.PowerTradingApp.createChart('segmentChart', traces, 'bar');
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