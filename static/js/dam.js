// DAM specific functionality
class DAMAnalytics {
    constructor() {
        this.app = window.PowerTradingApp;
        this.init();
    }

    async init() {
        await this.loadDAMData();
        this.setupEventListeners();
        
        // Refresh data every 5 minutes
        setInterval(() => this.loadDAMData(), 300000);
    }

    setupEventListeners() {
        const refreshBtn = document.getElementById('refreshForecast');
        if (refreshBtn) {
            refreshBtn.addEventListener('click', () => this.loadForecast());
        }
    }

    async loadDAMData() {
        try {
                    await Promise.all([
            this.loadKPIs(),
            this.loadForecast(),
            this.loadSegments()
        ]);
        } catch (error) {
            console.error('Failed to load DAM data:', error);
        }
    }

    async loadKPIs() {
        this.app.showLoading('dam-kpi-cards');
        
        const data = await this.app.apiCall('/dam/kpi');
        if (!data) return;

        const kpiContainer = document.getElementById('dam-kpi-cards');
        if (!kpiContainer) return;

        const kpiCards = [];

        // Enhanced KPIs for DAM page
        if (data['Total Demand Met (MW)']) {
            kpiCards.push(this.app.createKPICard(
                'Demand Met',
                data['Total Demand Met (MW)'].value,
                'fas fa-bolt',
                data['Total Demand Met (MW)'].change_pct,
                ' MW',
                timeBlock
            ));
        }

        const timeBlock = data.time_block ? ` (${data.time_block})` : '';
        if (data['Latest Market Clearing Price (Rs/MWh)']) {
            kpiCards.push(this.app.createKPICard(
                `MCP${timeBlock}`,
                data['Latest Market Clearing Price (Rs/MWh)'].value,
                'fas fa-rupee-sign',
                data['Latest Market Clearing Price (Rs/MWh)'].change_pct,
                ' Rs/MWh'
            ));
        }

        if (data['7D Rolling Avg MCP']) {
            kpiCards.push(this.app.createKPICard(
                '7-Day Avg MCP',
                data['7D Rolling Avg MCP'].value,
                'fas fa-chart-line',
                data['7D Rolling Avg MCP'].change_pct,
                ' Rs/MWh'
            ));
        }

        if (data['Price Spread (Peak vs Off-Peak, 7d avg)']) {
            kpiCards.push(this.app.createKPICard(
                'Peak-OffPeak Spread',
                data['Price Spread (Peak vs Off-Peak, 7d avg)'].value,
                'fas fa-expand-arrows-alt',
                data['Price Spread (Peak vs Off-Peak, 7d avg)'].change_pct,
                ' Rs/MWh'
            ));
        }

        if (data['Renewable Generation (%)']) {
            kpiCards.push(this.app.createKPICard(
                'Renewable Share',
                data['Renewable Generation (%)'].value,
                'fas fa-leaf',
                data['Renewable Generation (%)'].change_pct,
                '%'
            ));
        }

        if (data['MCP Volatility (Std Dev last 24h)']) {
            kpiCards.push(this.app.createKPICard(
                'Price Volatility (24h)',
                data['MCP Volatility (Std Dev last 24h)'].value,
                'fas fa-wave-square',
                data['MCP Volatility (Std Dev last 24h)'].change_pct
            ));
        }

        kpiContainer.innerHTML = kpiCards.join('');
    }

    // async loadForecast() {
    //     this.app.showLoading('forecastChart');
        
    //     const data = await this.app.apiCall('/dam/forecast');
    //     if (!data || !data.forecast) return;

    //     const forecastData = data.forecast;
    //     const timestamps = forecastData.map(d => new Date(d.Datetime));
    //     const actual = forecastData.map(d => d.Actual_MCP);
    //     const predicted = forecastData.map(d => d.Predicted_MCP);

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
    //             text: 'DAM MCP Forecast vs Actual (24 Hours)',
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

    //     this.app.createChart('forecastChart', traces, layout);

    //     // Update MAPE display
    //     const mapeElement = document.getElementById('forecastAccuracy');
    //     if (mapeElement && data.mape) {
    //         mapeElement.textContent = `MAPE: ${this.app.formatNumber(data.mape)}%`;
    //         mapeElement.className = `badge ${data.mape < 10 ? 'bg-success' : data.mape < 20 ? 'bg-warning' : 'bg-danger'} me-2`;
    //     }
    // }
    async loadForecast() {
        this.app.showLoading('forecastChart');
        
        const data = await this.app.apiCall('/dam/forecast');
        if (!data || !data.forecast) {
            // CLEAR loading state on error
            const container = document.getElementById('forecastChart');
            if (container) {
                container.innerHTML = '<div class="text-center text-muted p-4">Forecast data not available</div>';
            }
            return;
        }

        const forecastData = data.forecast;
        const timestamps = forecastData.map(d => new Date(d.Datetime));
        const actual = forecastData.map(d => d.Actual_MCP);
        const predicted = forecastData.map(d => d.Predicted_MCP);

        const traces = [
            {
                x: timestamps,
                y: actual,
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Actual MCP',
                line: { color: '#374151', width: 3 },
                marker: { size: 6 }
            },
            {
                x: timestamps,
                y: predicted,
                type: 'scatter',
                mode: 'lines+markers',
                name: 'Predicted MCP',
                line: { color: '#ef4444', width: 3, dash: 'dot' },
                marker: { size: 6 }
            }
        ];

        const layout = {
            xaxis: {
                title: 'Time',
                gridcolor: '#e5e7eb'
            },
            yaxis: {
                title: 'MCP (Rs/MWh)',
                gridcolor: '#e5e7eb'
            },
            hovermode: 'x unified'
        };

        // This will automatically clear loading state
        this.app.createChart('forecastChart', traces, layout);

        // Update MAPE display
        const mapeElement = document.getElementById('forecastAccuracy');
        if (mapeElement && data.mape) {
            mapeElement.textContent = `MAPE: ${this.app.formatNumber(data.mape)}%`;
            mapeElement.className = `badge ${data.mape < 10 ? 'bg-success' : data.mape < 20 ? 'bg-warning' : 'bg-danger'} me-2`;
        }
    }

    async loadSegments() {
        const data = await this.app.apiCall('/dam/segments');
        if (!data) return;

        const container = document.getElementById('damSegments');
        if (!container) return;

        let segmentsHtml = '';
        Object.entries(data).forEach(([segment, stats]) => {
            segmentsHtml += `
                <div class="segment-item">
                    <div class="segment-header">
                        <i class="fas fa-clock text-primary"></i>
                        ${segment}
                    </div>
                    <div class="segment-stats-grid">
                        <div class="stat-item">
                            <span class="stat-label">Avg MCP:</span>
                            <span class="stat-value">${this.app.formatNumber(stats['Avg MCP'])} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Max MCP:</span>
                            <span class="stat-value">${this.app.formatNumber(stats['Max MCP'])} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Min MCP:</span>
                            <span class="stat-value">${this.app.formatNumber(stats['Min MCP'])} Rs/MWh</span>
                        </div>
                        <div class="stat-item">
                            <span class="stat-label">Renewable %:</span>
                            <span class="stat-value">${this.app.formatPercentage(stats['Renewable %'])}</span>
                        </div>
                    </div>
                </div>
            `;
        });

        container.innerHTML = segmentsHtml;
    }


}

// Initialize DAM analytics when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new DAMAnalytics();
});
