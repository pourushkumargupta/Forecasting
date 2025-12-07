# Data Folder

Place your CSV data files in this folder.

## Required Files

### RTM_combined_23_25.csv
Real Time Market data with columns:
- Datetime
- MCP (Rs/MWh) *
- Purchase Bid (MW)
- Sell Bid (MW)
- Session ID (optional)

### DAM_combined_23_25.csv
Day Ahead Market data with columns:
- Datetime
- MCP (Rs/MWh) *
- Purchase Bid (MW)
- Sell Bid (MW)

### Hourly_Demand_Gen_DAMSnapshot.csv (Optional)
DAM snapshot data with columns:
- Date
- Hour
- MCP (Rs/MWh)
- Demand_Met(MW)
- Thermal_Gen(MW)
- Gas_Gen(MW)
- Nuclear_Gen(MW)
- Hydro_Gen (MW)
- Renewable_Gen(MW)
- Buy_Bid (MW)
- Sell_Bid (MW)
- MCV (MW)

### weather_data.csv (Optional)
Weather data with columns:
- date
- temperature
- humidity
- wind_speed

## Sample Data Format

```csv
Datetime,MCP (Rs/MWh) *,Purchase Bid (MW),Sell Bid (MW)
2023-01-01 00:00:00,1500.50,25000,24500
2023-01-01 00:15:00,1505.25,25100,24600
2023-01-01 00:30:00,1498.75,24900,24400
```
