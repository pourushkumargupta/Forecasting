// Forecast specific functionality
class ForecastAnalytics {
    constructor() {
        this.app = window.PowerTradingApp;
        this.init();
    }

    async init() {
        await this.loadForecastData();
        this.setupEventListeners();
    }

    setupEventListeners() {
        // DAM Forecast refresh button
        const refreshDAMBtn = document.getElementById('refreshDAMForecast');
        if (refreshDAMBtn) {
            refreshDAMBtn.addEventListener('click', () => this.loadDAMForecast());
        }

        // RTM Forecast refresh button
        const refreshRTMBtn = document.getElementById('refreshRTMForecast');
        if (refreshRTMBtn) {
            refreshRTMBtn.addEventListener('click', () => this.loadRTMForecast());
        }

        // Tab change listeners
        const shortTermTab = document.getElementById('short-term-tab');
        const midTermTab = document.getElementById('mid-term-tab');
        const longTermTab = document.getElementById('long-term-tab');

        if (shortTermTab) {
            shortTermTab.addEventListener('shown.bs.tab', () => {
                console.log('Short-term tab activated');
                this.loadForecastData();
            });
        }

        if (midTermTab) {
            midTermTab.addEventListener('shown.bs.tab', () => {
                console.log('Mid-term tab activated - showing development notice');
            });
        }

        if (longTermTab) {
            longTermTab.addEventListener('shown.bs.tab', () => {
                console.log('Long-term tab activated - showing development notice');
            });
        }
    }

    async loadForecastData() {
        console.log('Loading forecast data...');
        await Promise.all([
            this.loadDAMForecast(),
            this.loadRTMForecast()
        ]);
    }

    async loadDAMForecast() {
        try {
            this.app.showLoading('damForecastChart');
            
            const data = await this.app.apiCall('/dam-old/combined-forecast');
            if (!data || !data.combined_data) {
                const container = document.getElementById('damForecastChart');
                if (container) {
                    container.innerHTML = '<div class="text-center text-muted p-4">DAM forecast data not available</div>';
                }
                return;
            }

            const combinedData = data.combined_data;
            console.log('DAM Combined Forecast Data:', combinedData);

            // Separate prediction and forecast data (same as working DAM_old.js)
            const predictionData = combinedData.filter(d => d.Type === 'Prediction');
            const forecastData = combinedData.filter(d => d.Type === 'Forecast');

            console.log('DAM Prediction Data:', predictionData);
            console.log('DAM Forecast Data:', forecastData);

            // Create a continuous timeline with proper time formatting (same as working DAM_old.js)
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

            const traces = [];
            
            // Add prediction traces (Actual vs Predicted)
            if (predictionData.length > 0) {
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
                    name: 'Predicted MCP',
                    line: { color: '#ef4444', width: 3, dash: 'dot' },
                    marker: { size: 5, color: '#ef4444' }
                });
            }

            // Add forecast trace
            if (forecastData.length > 0) {
                traces.push({
                    x: allTimestamps.slice(predictionData.length),
                    y: forecastData.map(d => d.Predicted_MCP),
                    type: 'scatter',
                    mode: 'lines+markers',
                    name: 'Forecasted MCP',
                    line: { color: '#10b981', width: 3, dash: 'dash' },
                    marker: { size: 8, symbol: 'diamond', color: '#10b981' }
                });
            }

            const layout = {
                title: {
                    text: 'DAM Market Clearing Price Forecast',
                    font: { size: 16 }
                },
                xaxis: {
                    title: 'Time',
                    gridcolor: '#e5e7eb',
                    showgrid: true,
                    tickangle: 45
                },
                yaxis: {
                    title: 'MCP (Rs/MWh)',
                    gridcolor: '#e5e7eb',
                    showgrid: true
                },
                hovermode: 'x unified',
                legend: {
                    orientation: 'h',
                    y: -0.2
                },
                margin: { t: 60, b: 80, l: 60, r: 40 }
            };

            this.app.createChart('damForecastChart', traces, layout);

            // Update MAPE display
            const mapeElement = document.getElementById('damForecastMapeDisplay');
            if (mapeElement && data.mape) {
                mapeElement.textContent = `MAPE: ${data.mape.toFixed(2)}%`;
            }

        } catch (error) {
            console.error('Error loading DAM forecast:', error);
            const container = document.getElementById('damForecastChart');
            if (container) {
                container.innerHTML = '<div class="text-center text-danger p-4">Error loading DAM forecast data</div>';
            }
        }
    }

    async loadRTMForecast() {
        try {
            this.app.showLoading('rtmForecastChart');
            
            const data = await this.app.apiCall('/rtm/combined-forecast');
            if (!data || !data.combined_data) {
                const container = document.getElementById('rtmForecastChart');
                if (container) {
                    container.innerHTML = '<div class="text-center text-muted p-4">RTM forecast data not available</div>';
                }
                return;
            }

            const combinedData = data.combined_data;
            console.log('RTM Combined Forecast Data:', combinedData);

            // Separate prediction and forecast data (same as working RTM.js)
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

            // Create a continuous timeline with cleaner formatting (same as working RTM.js)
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
                    return `${month} ${day} ${time}`;
                }
                return time;
            });

            const layout = {
                title: {
                    text: 'RTM Market Clearing Price Forecast',
                    font: { size: 16 }
                },
                xaxis: {
                    title: 'Time',
                    gridcolor: '#e5e7eb',
                    showgrid: true,
                    tickangle: 45
                },
                yaxis: {
                    title: 'MCP (Rs/MWh)',
                    gridcolor: '#e5e7eb',
                    showgrid: true
                },
                hovermode: 'x unified',
                legend: {
                    orientation: 'h',
                    y: -0.2
                },
                margin: { t: 60, b: 80, l: 60, r: 40 }
            };

            this.app.createChart('rtmForecastChart', traces, layout);

            // Update MAPE display
            const mapeElement = document.getElementById('rtmForecastMapeDisplay');
            if (mapeElement && data.mape) {
                mapeElement.textContent = `MAPE: ${data.mape.toFixed(2)}%`;
            }

        } catch (error) {
            console.error('Error loading RTM forecast:', error);
            const container = document.getElementById('rtmForecastChart');
            if (container) {
                container.innerHTML = '<div class="text-center text-danger p-4">Error loading RTM forecast data</div>';
            }
        }
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', function() {
    if (window.PowerTradingApp) {
        window.forecastAnalytics = new ForecastAnalytics();
    } else {
        console.error('PowerTradingApp not found. Make sure main.js is loaded first.');
    }
});
