import pandas as pd
import numpy as np
import requests
import yfinance as yf
import time
import os
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict, Optional

# =============================================================================
# CONFIGURATION
# =============================================================================

# Alpha Vantage API (Not used - kept for future integration)
ALPHA_VANTAGE_API_KEY = "YOUR_ALPHA_VANTAGE_API_KEY_HERE"
ALPHA_VANTAGE_BASE_URL = "https://www.alphavantage.co/query"

# Stock Symbols
STOCK_SYMBOLS = [
    "AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META", "NFLX", "AMD", "INTC",
    "JPM", "BAC", "WFC", "GS", "MS", "XOM", "CVX", "COP", "EOG", "SLB",
    "JNJ", "PFE", "UNH", "ABBV", "TMO", "HD", "MCD", "NKE"
]

# Data Settings
HISTORICAL_DAYS = 365
OUTPUT_DIR = "../data/processed"

# Technical Indicators Parameters
RSI_PERIOD = 14
MACD_FAST = 12
MACD_SLOW = 26
MACD_SIGNAL = 9
BOLLINGER_PERIOD = 20
BOLLINGER_STD = 2

# Performance Settings
MAX_WORKERS = 5  # Number of parallel downloads
BATCH_SIZE = 5   # Process in batches to avoid rate limits

# =============================================================================
# TECHNICAL INDICATORS CALCULATION
# =============================================================================

def calculate_sma(data: pd.Series, period: int) -> pd.Series:
    """Calculate Simple Moving Average"""
    return data.rolling(window=period, min_periods=1).mean()

def calculate_ema(data: pd.Series, period: int) -> pd.Series:
    """Calculate Exponential Moving Average"""
    return data.ewm(span=period, adjust=False).mean()

def calculate_rsi(data: pd.Series, period: int = 14) -> pd.Series:
    """Calculate Relative Strength Index"""
    delta = data.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def calculate_macd(data: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple:
    """Calculate MACD, Signal Line, and Histogram"""
    ema_fast = calculate_ema(data, fast)
    ema_slow = calculate_ema(data, slow)
    macd = ema_fast - ema_slow
    signal_line = calculate_ema(macd, signal)
    return macd, signal_line

def calculate_bollinger_bands(data: pd.Series, period: int = 20, std: int = 2) -> tuple:
    """Calculate Bollinger Bands"""
    sma = calculate_sma(data, period)
    rolling_std = data.rolling(window=period).std()
    upper_band = sma + (rolling_std * std)
    lower_band = sma - (rolling_std * std)
    return upper_band, sma, lower_band

def calculate_volatility(data: pd.Series, period: int = 20) -> pd.Series:
    """Calculate historical volatility"""
    returns = data.pct_change()
    return returns.rolling(window=period).std() * np.sqrt(252) * 100

# =============================================================================
# DATA FETCHING
# =============================================================================

def fetch_stock_data_yahoo(symbol: str, period: str = "1y", max_retries: int = 3) -> Optional[pd.DataFrame]:
    """
    Fetch stock data from Yahoo Finance with retry logic
    Fast and no rate limits!
    """
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                sleep_time = 2 * (2 ** attempt)  # Exponential backoff
                print(f"  Retry {attempt + 1} for {symbol}, waiting {sleep_time}s...")
                time.sleep(sleep_time)
            
            print(f"Fetching {symbol}...")
            ticker = yf.Ticker(symbol)
            data = ticker.history(period=period, interval="1d")
            
            if data.empty:
                print(f"  ⚠ No data for {symbol}")
                continue
            
            # Reset index and prepare data
            data.reset_index(inplace=True)
            data['Symbol'] = symbol
            
            # Rename columns for consistency
            if 'Date' not in data.columns and 'Datetime' in data.columns:
                data['Date'] = data['Datetime']
            
            print(f"  ✓ {symbol}: {len(data)} days fetched")
            return data
            
        except Exception as e:
            print(f"  ✗ Error fetching {symbol}: {e}")
            if attempt == max_retries - 1:
                return None
    
    return None

def fetch_all_stocks_parallel(symbols: List[str]) -> pd.DataFrame:
    """
    Fetch all stocks in parallel using ThreadPoolExecutor
    Much faster than sequential fetching!
    """
    print(f"\n🚀 Starting parallel fetch for {len(symbols)} symbols...")
    print(f"⚡ Using {MAX_WORKERS} parallel workers\n")
    
    all_data = []
    start_time = time.time()
    
    # Process in batches to avoid overwhelming the API
    for i in range(0, len(symbols), BATCH_SIZE):
        batch = symbols[i:i + BATCH_SIZE]
        print(f"📦 Batch {i//BATCH_SIZE + 1}/{(len(symbols)-1)//BATCH_SIZE + 1}")
        
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            # Submit all tasks
            future_to_symbol = {
                executor.submit(fetch_stock_data_yahoo, symbol): symbol 
                for symbol in batch
            }
            
            # Collect results as they complete
            for future in as_completed(future_to_symbol):
                data = future.result()
                if data is not None and not data.empty:
                    all_data.append(data)
        
        # Small delay between batches
        if i + BATCH_SIZE < len(symbols):
            time.sleep(2)
    
    elapsed = time.time() - start_time
    print(f"\n✅ Fetch completed in {elapsed:.2f} seconds")
    print(f"📊 Successfully fetched {len(all_data)}/{len(symbols)} symbols\n")
    
    if not all_data:
        print("❌ No data fetched!")
        return pd.DataFrame()
    
    # Combine all data
    combined_df = pd.concat(all_data, ignore_index=True)
    return combined_df

# =============================================================================
# DATA PROCESSING & TECHNICAL INDICATORS
# =============================================================================

def process_to_powerbi_format(df: pd.DataFrame) -> pd.DataFrame:
    """
    Process raw data and add all technical indicators
    Creates PowerBI-ready fact table
    """
    print("🔧 Processing data and calculating technical indicators...")
    
    if df.empty:
        print("❌ No data to process!")
        return df
    
    # Sort data
    df = df.sort_values(['Symbol', 'Date']).reset_index(drop=True)
    
    # Clean date format
    df['Date'] = pd.to_datetime(df['Date']).dt.strftime('%Y-%m-%d')
    
    # Initialize result dataframe
    result = df[['Symbol', 'Date', 'Open', 'High', 'Low', 'Close', 'Volume']].copy()
    
    # Process each symbol
    processed_data = []
    
    for symbol in result['Symbol'].unique():
        symbol_df = result[result['Symbol'] == symbol].copy()
        
        # Skip if not enough data
        if len(symbol_df) < 50:
            print(f"  ⚠ {symbol}: Insufficient data ({len(symbol_df)} days)")
            processed_data.append(symbol_df)
            continue
        
        # Calculate technical indicators
        close_prices = symbol_df['Close']
        
        # Moving Averages
        symbol_df['SMA_20'] = calculate_sma(close_prices, 20)
        symbol_df['SMA_50'] = calculate_sma(close_prices, 50)
        symbol_df['EMA_12'] = calculate_ema(close_prices, MACD_FAST)
        symbol_df['EMA_26'] = calculate_ema(close_prices, MACD_SLOW)
        
        # RSI
        symbol_df['RSI'] = calculate_rsi(close_prices, RSI_PERIOD)
        
        # MACD
        macd, signal = calculate_macd(close_prices, MACD_FAST, MACD_SLOW, MACD_SIGNAL)
        symbol_df['MACD'] = macd
        symbol_df['MACD_Signal'] = signal
        
        # Bollinger Bands
        bb_upper, bb_middle, bb_lower = calculate_bollinger_bands(close_prices, BOLLINGER_PERIOD, BOLLINGER_STD)
        symbol_df['BB_Upper'] = bb_upper
        symbol_df['BB_Middle'] = bb_middle
        symbol_df['BB_Lower'] = bb_lower
        
        # Daily Return
        symbol_df['Daily_Return'] = close_prices.pct_change() * 100
        
        # Volatility
        symbol_df['Volatility'] = calculate_volatility(close_prices)
        
        processed_data.append(symbol_df)
        print(f"  ✓ {symbol}: All indicators calculated")
    
    # Combine all processed data
    final_df = pd.concat(processed_data, ignore_index=True)
    
    # Define column order for PowerBI
    column_order = [
        'Symbol', 'Date', 'Open', 'High', 'Low', 'Close', 'Volume',
        'SMA_20', 'SMA_50', 'EMA_12', 'EMA_26', 'RSI', 'MACD', 'MACD_Signal',
        'BB_Upper', 'BB_Middle', 'BB_Lower', 'Daily_Return', 'Volatility'
    ]
    
    final_df = final_df[column_order]
    
    print(f"\n✅ Processing complete!")
    print(f"📊 Total records: {len(final_df):,}")
    print(f"📅 Date range: {final_df['Date'].min()} to {final_df['Date'].max()}")
    
    return final_df

# =============================================================================
# SAVE DATA
# =============================================================================

def save_powerbi_data(df: pd.DataFrame, filename: str = "powerbi_fact_table.csv"):
    """Save processed data to PowerBI fact table CSV"""
    if df.empty:
        print("❌ No data to save!")
        return
    
    # Create output directory if it doesn't exist
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    
    # Save file
    filepath = os.path.join(OUTPUT_DIR, filename)
    df.to_csv(filepath, index=False)
    
    file_size = os.path.getsize(filepath) / (1024 * 1024)  # MB
    print(f"\n💾 Data saved successfully!")
    print(f"📁 Location: {filepath}")
    print(f"📦 File size: {file_size:.2f} MB")
    print(f"📊 Rows: {len(df):,}")
    print(f"📋 Columns: {len(df.columns)}")

def create_summary_report(df: pd.DataFrame):
    """Create a quick summary report"""
    if df.empty:
        return
    
    print("\n" + "="*60)
    print("📈 MARKET SUMMARY REPORT")
    print("="*60)
    
    # Latest data for each symbol
    latest = df.groupby('Symbol').last().reset_index()
    
    # Calculate statistics
    total_stocks = len(latest)
    gainers = len(latest[latest['Daily_Return'] > 0])
    losers = len(latest[latest['Daily_Return'] < 0])
    avg_return = latest['Daily_Return'].mean()
    avg_volume = latest['Volume'].mean()
    
    print(f"Total Stocks: {total_stocks}")
    print(f"Gainers: {gainers} ({gainers/total_stocks*100:.1f}%)")
    print(f"Losers: {losers} ({losers/total_stocks*100:.1f}%)")
    print(f"Average Return: {avg_return:.2f}%")
    print(f"Average Volume: {avg_volume:,.0f}")
    
    # Top performers
    print(f"\n🏆 Top 5 Performers:")
    top5 = latest.nlargest(5, 'Daily_Return')[['Symbol', 'Close', 'Daily_Return']]
    for idx, row in top5.iterrows():
        print(f"  {row['Symbol']}: ${row['Close']:.2f} ({row['Daily_Return']:+.2f}%)")
    
    # Worst performers
    print(f"\n📉 Bottom 5 Performers:")
    bottom5 = latest.nsmallest(5, 'Daily_Return')[['Symbol', 'Close', 'Daily_Return']]
    for idx, row in bottom5.iterrows():
        print(f"  {row['Symbol']}: ${row['Close']:.2f} ({row['Daily_Return']:+.2f}%)")
    
    print("="*60)



# =============================================================================
# MAIN EXECUTION
# =============================================================================

def main():
    """
    Main function - Fast Stock Fetcher & PowerBI Processor
    """
    print("\n" + "="*60)
    print("⚡ FAST STOCK DATA FETCHER")
    print("="*60)
    print(f"🔑 API: Yahoo Finance (Free, No Limits)")
    print(f"📊 Stocks: {len(STOCK_SYMBOLS)}")
    print(f"📅 Period: {HISTORICAL_DAYS} days")
    print(f"🎯 Output: PowerBI Tables")
    print("="*60 + "\n")
    
    start_time = time.time()
    
    try:
        # =================================================================
        # PART 1: STOCK MARKET DATA
        # =================================================================
        print("📡 PART 1: FETCHING STOCK DATA")
        print("-" * 60)
        raw_stock_data = fetch_all_stocks_parallel(STOCK_SYMBOLS)
        
        if not raw_stock_data.empty:
            print("\n🔧 PROCESSING STOCK DATA")
            print("-" * 60)
            stock_data = process_to_powerbi_format(raw_stock_data)
            stock_data['Asset_Type'] = 'Stock'  # Add identifier
            
            print("\n💾 SAVING STOCK DATA")
            print("-" * 60)
            save_powerbi_data(stock_data, "powerbi_stocks_table.csv")
            # Also save as the original fact table name for backward compatibility
            save_powerbi_data(stock_data, "powerbi_fact_table.csv")
            create_summary_report(stock_data)
        else:
            print("❌ No stock data fetched!")
            stock_data = pd.DataFrame()

        # =================================================================
        # SUMMARY
        # =================================================================
        total_time = time.time() - start_time
        print("\n" + "="*60)
        print("✅ ALL PROCESSING COMPLETE!")
        print("="*60)
        print(f"⏱️  Total execution time: {total_time:.2f} seconds")
        print(f"📁 Files created in: {os.path.abspath(OUTPUT_DIR)}")
        print("\n📋 Files generated:")
        print("   1. powerbi_fact_table.csv - Stock data (original format)")
        print("   2. powerbi_stocks_table.csv - Stock data (with Asset_Type)")
        print("\n🎯 Import these CSV files into Power BI!")
        print("   • Use powerbi_fact_table.csv for your existing dashboard")
        print("="*60 + "\n")
        
    except Exception as e:
        print(f"\n❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()


