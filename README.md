# Stock Market Analysis

## Overview

This project provides automated stock market data collection and analysis for Power BI visualization. It fetches historical stock data, calculates technical indicators, and generates CSV files ready for import into Power BI dashboards.

The system uses Yahoo Finance API to retrieve stock market data for a predefined list of stocks across multiple sectors including Technology, Finance, Healthcare, Energy, and Consumer goods.

## Features

- Parallel data fetching for improved performance
- Historical data collection (365 days)
- Technical indicator calculations:
  - Simple Moving Averages (SMA 20, SMA 50)
  - Exponential Moving Averages (EMA 12, EMA 26)
  - Relative Strength Index (RSI)
  - MACD and Signal Line
  - Bollinger Bands
  - Daily Returns
  - Volatility metrics
- Power BI ready CSV output
- Market summary reports

## Project Structure

```
Stock Market/
├── data/
│   └── processed/          # Output CSV files
├── scripts/
│   └── fast_stock_fetcher.py    # Main data fetching script
├── requirements.txt        # Python dependencies
├── Stock_Analysis.pbix     # Power BI dashboard
└── README.md
```

## Requirements

- Python 3.8 or higher
- Internet connection for API access

## Installation

1. Clone or download this repository

2. Install required Python packages:
```bash
pip install -r requirements.txt
```

## Usage

### Running the Data Fetcher

Navigate to the project directory and run:

```bash
python scripts/fast_stock_fetcher.py
```

The script will:
1. Fetch historical data for all configured stocks
2. Calculate technical indicators
3. Generate CSV files in the `data/processed/` directory

### Output Files

The script generates two CSV files:

- `powerbi_fact_table.csv` - Main dataset with all stock data and technical indicators
- `powerbi_stocks_table.csv` - Same data with an additional Asset_Type column

### Importing to Power BI

1. Open the Power BI file (`Stock_Analysis.pbix`)
2. Go to Home > Transform Data > Data Source Settings
3. Update the file path to point to your `data/processed/` directory
4. Refresh the data

## Configuration

### Modifying Stock Symbols

Edit the `STOCK_SYMBOLS` list in `scripts/stock_data_fetcher.py`:

```python
STOCK_SYMBOLS = [
    "AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "NFLX", "AMD", "INTC",
    "JPM", "BAC", "WFC", "GS", "MS", "XOM", "CVX", "COP", "EOG", "SLB",
    "JNJ", "PFE", "UNH", "ABBV", "TMO", "HD", "MCD", "NKE"
]
```

### Adjusting Parameters

Key parameters can be modified in the configuration section:

- `HISTORICAL_DAYS` - Number of days of historical data (default: 365)
- `MAX_WORKERS` - Number of parallel download threads (default: 5)
- `BATCH_SIZE` - Batch size for API requests (default: 5)
- Technical indicator periods (RSI, MACD, Bollinger Bands)

## Data Sources

This project uses Yahoo Finance API through the yfinance Python library. No API key is required.

## Troubleshooting

### Common Issues

**No data fetched:**
- Check internet connection
- Verify stock symbols are valid
- Some symbols may be delisted or unavailable

**Import errors:**
- Ensure all dependencies are installed: `pip install -r requirements.txt`

**Performance issues:**
- Reduce `MAX_WORKERS` if experiencing connection timeouts
- Increase `BATCH_SIZE` delay if hitting rate limits

## License

This project is provided as-is for educational and analytical purposes.

## Disclaimer

This tool is for informational purposes only. Stock market data and technical indicators should not be used as the sole basis for investment decisions. Always conduct thorough research and consult with financial advisors before making investment decisions.

