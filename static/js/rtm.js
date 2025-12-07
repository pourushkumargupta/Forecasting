// RTM specific functionality
class RTMAnalytics {
    constructor() {
        this.app = window.PowerTradingApp;
        // Cache clear interval in minutes (configurable)
        this.cacheClearIntervalMinutes = 30;
        // Track if this is the first time loading RTM in this session using sessionStorage
        this.isFirstLoad = !sessionStorage.getItem('rtmDataProcessingInitialized');
        this.init();
    }

    async init() {
        // Execute data processing only on first load
        if (this.isFirstLoad) {
            console.log('First time loading RTM - executing data processing...');
            await this.autoExecuteDataProcessing();
            sessionStorage.setItem('rtmDataProcessingInitialized', 'true');
            sessionStorage.setItem('rtmDataProcessingTimestamp', Date.now().toString());
            console.log('Data processing completed for first load');
        } else {
            const timestamp = sessionStorage.getItem('rtmDataProcessingTimestamp');
            const timeAgo = timestamp ? Math.floor((Date.now() - parseInt(timestamp)) / 1000) : 'unknown';
            console.log(`RTM already initialized in this session (${timeAgo}s ago) - skipping data processing`);
        }
        
        await this.loadRTMData();
        this.setupEventListeners();
        
        // Refresh data every 2 minutes for RTM (more frequent)
        // setInterval(() => this.loadRTMData(), 120000);
        
        // Note: Global data processing timer is handled in main.js
        // This ensures the timer continues even when switching tabs
        
        // Clear RTM cache every 30 minutes to ensure fresh data
        if (!window.cacheClearInterval) {
            window.cacheClearInterval = setInterval(() => this.autoClearRTMCache(), this.cacheClearIntervalMinutes * 60 * 1000);
        }
        
        // Log next scheduled times
        const nextCacheClear = new Date(Date.now() + this.cacheClearIntervalMinutes * 60 * 1000);
        console.log(`RTM Analytics initialized with auto-refresh (2min) and auto-cache-clear (${this.cacheClearIntervalMinutes}min)`);
        console.log(`Global data processing timer managed by main.js (15min intervals)`);
        console.log(`Next RTM cache clear scheduled for: ${nextCacheClear.toLocaleTimeString()}`);
    }

    setupEventListeners() {
        const refreshCombinedBtn = document.getElementById('refreshRTMCombinedForecast');
        if (refreshCombinedBtn) {
            refreshCombinedBtn.addEventListener('click', () => this.loadRTMCombinedForecast());
        }

        const timeRange = document.getElementById('rtmTimeRange');
        if (timeRange) {
            timeRange.addEventListener('change', (e) => {
                this.loadRTMChart(parseInt(e.target.value));
            });
        }

        // Clear cache button
        const clearCacheBtn = document.getElementById('clearCacheBtn');
        if (clearCacheBtn) {
            clearCacheBtn.addEventListener('click', () => this.clearCache());
        }
    }

    async loadRTMData() {
        try {
            await Promise.all([
                this.loadRTMKPIs(),
                this.loadRTMCombinedForecast(),
                this.loadRTMChart(1),
                this.loadRTMSegmentChart()
            ]);
        } catch (error) {
            console.error('Failed to load RTM data:', error);
        }
    }

    async loadRTMKPIs() {
        try {
            const data = await this.app.apiCall('/rtm/kpi');
            if (!data) return;

            const container = document.getElementById('rtmKPIs');
            if (!container) return;

            const timeBlock = data.time_block || '';
            const kpiItems = [
                {
                    title: `MCP${timeBlock ? ' (' + timeBlock + ')' : ''}`,
                    value: data.current_mcp?.value || 0,
                    unit: data.current_mcp?.unit || ' Rs/MWh',
                    icon: 'fas fa-rupee-sign',
                    change: data.current_mcp?.change || 0,
                    description: data.current_mcp?.description || 'Current Market Clearing Price'
                },
                {
                    title: 'Avg MCP (24h)',
                    value: data.avg_mcp?.value || 0,
                    unit: data.avg_mcp?.unit || ' Rs/MWh',
                    icon: 'fas fa-chart-line',
                    change: data.avg_mcp?.change || 0,
                    description: data.avg_mcp?.description || '24-Hour Average MCP'
                },
                {
                    title: 'Purchase Bid',
                    value: data.purchase_bid?.value || 0,
                    unit: data.purchase_bid?.unit || ' MW',
                    icon: 'fas fa-arrow-up',
                    change: data.purchase_bid?.change || 0,
                    description: data.purchase_bid?.description || 'Purchase Bid Volume'
                },
                {
                    title: 'Sell Bid',
                    value: data.sell_bid?.value || 0,
                    unit: data.sell_bid?.unit || ' MW',
                    icon: 'fas fa-arrow-down',
                    change: data.sell_bid?.change || 0,
                    description: data.sell_bid?.description || 'Sell Bid Volume'
                },
                {
                    title: `BID GAP${timeBlock ? ' (' + timeBlock + ')' : ''}`,
                    value: data.net_bid?.value || 0,
                    unit: data.net_bid?.unit || ' MW',
                    icon: 'fas fa-exchange-alt',
                    change: data.net_bid?.change || 0,
                    description: data.net_bid?.description || 'Net Bid Volume (Purchase - Sell)'
                },
                {
                    title: 'Price Volatility',
                    value: data.volatility?.value || 0,
                    unit: data.volatility?.unit || ' Rs/MWh',
                    icon: 'fas fa-chart-bar',
                    change: data.volatility?.change || 0,
                    description: data.volatility?.description || '24h Price Volatility'
                }
            ];

            container.innerHTML = kpiItems.map(item => {
                const changeIcon = item.change > 0 ? 'fas fa-arrow-up' : item.change < 0 ? 'fas fa-arrow-down' : '';
                const changeClass = item.change > 0 ? 'positive' : item.change < 0 ? 'negative' : '';
                const changeText = item.change !== 0 ? `${item.change > 0 ? '+' : ''}${item.change.toFixed(2)}%` : '';
                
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
        } catch (error) {
            console.error('Failed to load RTM KPIs:', error);
        }
    }

    async loadRTMCombinedForecast() {
        try {
            this.app.showLoading('rtmCombinedForecastChart');
            
            const data = await this.app.apiCall('/rtm/combined-forecast');
            if (!data || !data.combined_data) {
                console.error('No combined forecast data received');
                return;
            }

            const combinedData = data.combined_data;
            console.log('RTM Combined Forecast Data:', combinedData);

            // Separate prediction and forecast data
            const predictionData = combinedData.filter(d => d.Type === 'Prediction');
            const forecastData = combinedData.filter(d => d.Type === 'Forecast');

            console.log('RTM Prediction Data:', predictionData);
            console.log('RTM Forecast Data:', forecastData);

            // Create traces
            const traces = [];

            // Prediction trace (Actual vs Predicted)
            if (predictionData.length > 0) {
                const predictionTimestamps = predictionData.map(d => new Date(d.Datetime));
                const actualValues = predictionData.map(d => d.Actual_MCP);
                const predictedValues = predictionData.map(d => d.Predicted_MCP);

                traces.push({
                    x: predictionTimestamps,
                    y: actualValues,
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Actual MCP',
                    line: { color: '#374151', width: 3 },
                    marker: { size: 6 }
                });

                traces.push({
                    x: predictionTimestamps,
                    y: predictedValues,
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Predicted MCP',
                    line: { color: '#ef4444', width: 3, dash: 'dot' },
                    marker: { size: 6 }
                });
            }

            // Forecast trace
            if (forecastData.length > 0) {
                const forecastTimestamps = forecastData.map(d => new Date(d.Datetime));
                const forecastValues = forecastData.map(d => d.Predicted_MCP);

                traces.push({
                    x: forecastTimestamps,
                    y: forecastValues,
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Forecasted MCP',
                    line: { color: '#10b981', width: 3, dash: 'dash' },
                    marker: { size: 8, symbol: 'diamond' }
                });
            }

            // Create a continuous timeline with cleaner formatting
            const allData = [...predictionData, ...forecastData];
            const allTimestamps = allData.map((d, index) => {
                const date = new Date(d.Datetime);
                const time = date.toLocaleTimeString('en-US', {
                    hour: '2-digit',
                    minute: '2-digit',
                    hour12: false
                });

                // Show date only at the start of each day, otherwise just time
                if (index === 0 || date.getHours() === 0 && date.getMinutes() === 0) {
                    const month = date.toLocaleDateString('en-US', { month: 'short' });
                    const day = date.getDate();
                    return `${month} ${day.toString().padStart(2, '0')}`;
                }
                return time;
            });

            const layout = {
                xaxis: {
                    title: 'Time',
                    type: 'date',
                    tickformat: '%H:%M',
                    nticks: 8,
                    tickangle: 0,
                    gridcolor: '#e5e7eb'
                },
                yaxis: {
                    title: 'MCP (Rs/MWh)',
                    gridcolor: '#e5e7eb',
                    tickformat: ',.0f',
                    separatethousands: true,
                    tickmode: 'auto',
                    nticks: 5,
                    tickangle: 0
                },
                hovermode: 'x unified',
                legend: {
                    orientation: 'h',
                    y: -0.2
                },
                margin: { l: 80, r: 80, t: 20, b: 70 }
            };

            this.app.createChart('rtmCombinedForecastChart', traces, layout);

            // Update MAPE display
            const mapeElement = document.getElementById('rtmCombinedMapeDisplay');
            if (mapeElement && data.mape) {
                mapeElement.textContent = `MAPE: ${this.app.formatNumber(data.mape)}%`;
                mapeElement.className = `badge ${data.mape < 10 ? 'bg-success' : data.mape < 20 ? 'bg-warning' : 'bg-danger'} me-2`;
            }

        } catch (error) {
            console.error('Failed to load RTM combined forecast:', error);
            this.app.showNotification('Error loading RTM combined forecast', 'error');
        }
    }



    calculateStandardDeviation(values) {
        if (values.length === 0) return 0;
        const mean = values.reduce((sum, val) => sum + val, 0) / values.length;
        const squaredDiffs = values.map(val => Math.pow(val - mean, 2));
        const avgSquaredDiff = squaredDiffs.reduce((sum, val) => sum + val, 0) / values.length;
        return Math.sqrt(avgSquaredDiff);
    }

    async loadRTMChart(days = 1) {
        this.app.showLoading('rtmChart');
        
        const data = await this.app.apiCall(`/rtm/historical?days=${days}`);
        if (!data || !data.length) return;

        const timestamps = data.map(d => new Date(d.timestamp));
        const mcpData = data.map(d => d.mcp);
        const purchaseBid = data.map(d => d.purchase_bid);
        const sellBid = data.map(d => d.sell_bid);

        const traces = [
            {
                x: timestamps,
                y: mcpData,
                type: 'scatter',
                mode: 'lines',
                name: 'MCP',
                line: { color: '#3b82f6', width: 2 },
                yaxis: 'y'
            },
            {
                x: timestamps,
                y: purchaseBid,
                type: 'scatter',
                mode: 'lines',
                name: 'Purchase Bid',
                line: { color: '#10b981', width: 2 },
                yaxis: 'y2'
            },
            {
                x: timestamps,
                y: sellBid,
                type: 'scatter',
                mode: 'lines',
                name: 'Sell Bid',
                line: { color: '#ef4444', width: 2 },
                yaxis: 'y2'
            }
        ];

                    const layout = {
                xaxis: {
                    title: 'Time',
                    gridcolor: '#e5e7eb'
                },
                yaxis: {
                    title: 'MCP (Rs/MWh)',
                    titlefont: { color: '#3b82f6' },
                    tickfont: { color: '#3b82f6' },
                    gridcolor: '#e5e7eb'
                },
                yaxis2: {
                    title: 'Bid Volume (MW)',
                    titlefont: { color: '#10b981' },
                    tickfont: { color: '#10b981' },
                    overlaying: 'y',
                    side: 'right'
                },
                legend: {
                    orientation: 'h',
                    y: -0.2,
                    
                },
                hovermode: 'x unified',
                margin: { t: 20 }
            };

        this.app.createChart('rtmChart', traces, layout);
    }

    async loadRTMSegmentChart() {
        try {
            const data = await this.app.apiCall('/rtm/segments');
            if (!data) return;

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
                    marker: { color: '#3b82f6' }
                },
                {
                    x: segments,
                    y: maxMCP,
                    type: 'bar',
                    name: 'Max MCP',
                    marker: { color: '#ef4444' }
                },
                {
                    x: segments,
                    y: minMCP,
                    type: 'bar',
                    name: 'Min MCP',
                    marker: { color: '#10b981' }
                }
            ];

            const layout = {
                xaxis: {
                    title: ' ',
                    gridcolor: '#e5e7eb'
                },
                yaxis: {
                    title: 'MCP (Rs/MWh)',
                    gridcolor: '#e5e7eb',
                    tickformat: ',.0f',
                    separatethousands: true
                },
                barmode: 'group',
                hovermode: 'x unified',
                legend: {
                    orientation: 'h',
                    y: -0.2,
                    
                },
                margin: { l: 60, r: 30, t: 20, b: 80 }
            };

            this.app.createChart('rtmSegmentChart', traces, layout);
        } catch (error) {
            console.error('Failed to load RTM segment chart:', error);
        }
    }



    async clearCache() {
        try {
            const clearCacheBtn = document.getElementById('clearCacheBtn');
            const originalText = clearCacheBtn.innerHTML;
            
            // Disable button and show loading state
            clearCacheBtn.disabled = true;
            clearCacheBtn.innerHTML = '<i class="fas fa-spinner fa-spin"></i> Clearing...';
            
            // Show loading popup
            this.showDataProcessingPopup();
            
            // Call the API to clear cache
            const response = await fetch('/api/clear-cache', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });
            
            const result = await response.json();
            
            // Hide loading popup
            this.hideDataProcessingPopup();
            
            if (result.success) {
                this.app.showNotification('Cache cleared successfully! Reloading data...', 'success');
                // Reload RTM data after cache clear
                setTimeout(async () => {
                    await this.loadRTMData();
                }, 1000);
            } else {
                this.app.showNotification(`Failed to clear cache: ${result.message}`, 'error');
            }
            
        } catch (error) {
            console.error('Error clearing cache:', error);
            this.hideDataProcessingPopup();
            this.app.showNotification('Error clearing cache. Please try again.', 'error');
        } finally {
            // Re-enable button and restore original text
            const clearCacheBtn = document.getElementById('clearCacheBtn');
            clearCacheBtn.disabled = false;
            clearCacheBtn.innerHTML = '<i class="fas fa-broom"></i><span class="d-none d-md-inline">Clear Cache</span>';
        }
    }

    async autoExecuteDataProcessing() {
        try {
            console.log('Auto-executing data processing (15-minute interval)...');
            
            // Show loading popup
            this.showDataProcessingPopup();
            
            // Call the API to execute data processing
            const response = await fetch('/api/execute-data-processing', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });
            
            const result = await response.json();
            
            // Hide loading popup
            this.hideDataProcessingPopup();
            
            if (result.success) {
                console.log('Data processing auto-executed successfully');
                console.log('Data processing output:', result.output);
                // Show a brief notification
                const notification = this.app.showNotification('Data automatically updated from IEX', 'success');
                // Auto-dismiss after 3 seconds
                setTimeout(() => {
                    if (notification && notification.remove) {
                        notification.remove();
                    }
                }, 3000);
                // Reload RTM data after successful update
                setTimeout(async () => {
                    console.log('Reloading RTM data after auto data processing...');
                    await this.loadRTMData();
                }, 2000);
                
                // Log next scheduled data processing
                const nextDataProcessing = new Date(Date.now() + 15 * 60 * 1000);
                console.log(`Next data processing scheduled for: ${nextDataProcessing.toLocaleTimeString()}`);
            } else {
                console.error('Failed to auto-execute data processing:', result.message);
                this.app.showNotification(`Failed to update data: ${result.message}`, 'error');
            }
            
        } catch (error) {
            console.error('Error auto-executing data processing:', error);
            this.hideDataProcessingPopup();
            this.app.showNotification('Error updating data. Please try again.', 'error');
        }
    }

    async autoClearRTMCache() {
        try {
            console.log('Auto-clearing RTM cache (30-minute interval)...');
            
            // Call the API to clear only RTM cache
            const response = await fetch('/api/clear-rtm-cache', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });
            
            const result = await response.json();
            
            if (result.success) {
                console.log('RTM cache auto-cleared successfully');
                // Show a brief notification that auto-dismisses
                const notification = this.app.showNotification('RTM cache auto-refreshed', 'info');
                // Auto-dismiss after 3 seconds
                setTimeout(() => {
                    if (notification && notification.remove) {
                        notification.remove();
                    }
                }, 3000);
                // Reload RTM data after cache clear
                await this.loadRTMData();
                console.log('RTM data reloaded after auto cache clear');
                
                // Log next scheduled cache clear
                const nextCacheClear = new Date(Date.now() + this.cacheClearIntervalMinutes * 60 * 1000);
                console.log(`Next RTM cache clear scheduled for: ${nextCacheClear.toLocaleTimeString()}`);
            } else {
                console.error('Failed to auto-clear RTM cache:', result.message);
            }
            
        } catch (error) {
            console.error('Error auto-clearing RTM cache:', error);
        }
    }

    showDataProcessingPopup() {
        // Create popup if it doesn't exist
        if (!document.getElementById('dataProcessingPopup')) {
            const popup = document.createElement('div');
            popup.id = 'dataProcessingPopup';
            popup.className = 'data-processing-popup';
            popup.innerHTML = `
                <div class="popup-content">
                    <div class="popup-header">
                        <i class="fas fa-sync-alt fa-spin"></i>
                        <h4>Updating Data from IEX</h4>
                    </div>
                    <div class="popup-body">
                        <p>Please wait while we extract the latest market data from IEX...</p>
                        <div class="progress-bar">
                            <div class="progress-fill"></div>
                        </div>
                    </div>
                </div>
            `;
            document.body.appendChild(popup);
        }
        
        // Show the popup
        const popup = document.getElementById('dataProcessingPopup');
        popup.style.display = 'flex';
    }

    hideDataProcessingPopup() {
        const popup = document.getElementById('dataProcessingPopup');
        if (popup) {
            popup.style.display = 'none';
        }
    }

    // Method to reset the session flag (for testing purposes)
    resetSessionFlag() {
        sessionStorage.removeItem('rtmDataProcessingInitialized');
        console.log('Session flag reset - next RTM load will trigger data processing');
    }

    // async loadRTMForecast() {
    //     this.app.showLoading('rtmForecastChart');
        
    //     const data = await this.app.apiCall('/rtm/forecast');
    //     if (!data || !data.forecast) return;

    //     const forecastData = data.forecast;
    //     const timestamps = forecastData.map(d => new Date(d.Datetime));
    //     const actual = forecastData.map(d => d.Actual);
    //     const predicted = forecastData.map(d => d.Forecast);

    //     const traces = [
    //         {
    //             x: timestamps,
    //             y: actual,
    //             type: 'scatter',
    //             mode: 'lines+markers',
    //             name: 'Actual MCP',
    //             line: { color: '#374151', width: 3 },
    //             marker: { size: 6 }
    //         },
    //         {
    //             x: timestamps,
    //             y: predicted,
    //             type: 'scatter',
    //             mode: 'lines+markers',
    //             name: 'Predicted MCP',
    //             line: { color: '#ef4444', width: 3, dash: 'dot' },
    //             marker: { size: 6 }
    //         }
    //     ];

    //     const layout = {
    //         title: {
    //             text: 'RTM MCP Forecast vs Actual (24 Hours)',
    //             font: { size: 18, color: '#374151' }
    //         },
    //         xaxis: {
    //             title: 'Time',
    //             gridcolor: '#e5e7eb'
    //         },
    //         yaxis: {
    //             title: 'MCP (Rs/MWh)',
    //             gridcolor: '#e5e7eb'
    //         },
    //         hovermode: 'x unified'
    //     };

    //     this.app.createChart('rtmForecastChart', traces, layout);

    //     // Update MAPE display
    //     const mapeElement = document.getElementById('rtmForecastAccuracy');
    //     if (mapeElement && data.mape) {
    //         mapeElement.textContent = `MAPE: ${this.app.formatNumber(data.mape)}%`;
    //         mapeElement.className = `badge ${data.mape < 10 ? 'bg-success' : data.mape < 20 ? 'bg-warning' : 'bg-danger'}`;
    //     }
    // }

}

// Initialize RTM analytics when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.rtmAnalytics = new RTMAnalytics();
});
