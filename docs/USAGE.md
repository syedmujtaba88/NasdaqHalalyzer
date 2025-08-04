# NASDAQ Halalyzer - Usage Guide

## Main Command Line Interface

The `nasdaq_halalyzer.py` script is your main entry point for all NASDAQ data operations.

### Quick Start

```bash
# First, fetch basic stock data
python nasdaq_halalyzer.py fetch

# Then enhance with detailed summary data
python nasdaq_halalyzer.py enhance --limit 50

# Check current status
python nasdaq_halalyzer.py status
```

## Commands

### 1. Fetch Basic Stock Data

Retrieves stock listing data from NASDAQ API and stores in database.

```bash
# Fetch default 100 stocks
python nasdaq_halalyzer.py fetch

# Fetch specific number of stocks
python nasdaq_halalyzer.py fetch --limit 500

# Fetch with pagination
python nasdaq_halalyzer.py fetch --limit 1000 --offset 500
```

**Note**: The NASDAQ API typically returns all available stocks (~7000) regardless of limit parameter.

### 2. Enhance with Summary Data

Adds detailed information (exchange, volume, dividends, 52-week ranges, etc.) to existing stock records.

```bash
# Enhance 100 stocks with summary data
python nasdaq_halalyzer.py enhance

# Enhance ALL stocks that don't have summary data yet
python nasdaq_halalyzer.py enhance --all

# Enhance specific number of stocks
python nasdaq_halalyzer.py enhance --limit 200

# Enhance specific symbols only
python nasdaq_halalyzer.py enhance --symbols AAPL NVDA MSFT
python nasdaq_halalyzer.py enhance --symbols AAPL,NVDA,MSFT  # comma-separated also works
```

### 3. Database Status

Shows current database statistics and completion status.

```bash
python nasdaq_halalyzer.py status
```

Example output:
```
BASIC STOCK DATA:
  Total stocks: 6984
  With prices: 6984
  With market cap: 5969
  Unique sectors: 12
  Unique countries: 59
  IPO year range: 1925 - 2025

ENHANCEMENT DATA:
  With exchange data: 5
  With price targets: 5
  With volume data: 5
  With 52-week data: 5
  With dividend data: 4
  Unique exchanges: 1
  Enhancement completion: 5/6984 (0.1%)
```

## Recommended Workflow

1. **Initial Setup**: Run basic fetch to populate database
   ```bash
   python nasdaq_halalyzer.py fetch
   ```

2. **Check Status**: Verify data was loaded
   ```bash
   python nasdaq_halalyzer.py status
   ```

3. **Enhance Data**: Add detailed summary information
   ```bash
   # Start with a small batch to test
   python nasdaq_halalyzer.py enhance --limit 50
   
   # If successful, enhance all remaining stocks
   python nasdaq_halalyzer.py enhance --all
   ```

4. **Monitor Progress**: Check completion status
   ```bash
   python nasdaq_halalyzer.py status
   ```

## Options Reference

### Fetch Options
- `--limit`: Number of stocks to fetch (default: 100)
- `--offset`: Starting offset for pagination (default: 0)

### Enhance Options
- `--all`: Process ALL stocks needing enhancement
- `--limit`: Maximum stocks to process (default: 100) 
- `--symbols`: Specific symbols to enhance (space or comma separated)

### Error Handling

The script includes comprehensive error handling:
- Database connection failures
- API rate limiting and errors
- Invalid symbols
- Interrupted operations (Ctrl+C)

## Performance Notes

- **Fetch**: Very fast, typically completes in under 1 minute for all ~7000 stocks
- **Enhance**: Slower due to individual API calls per symbol (~1-2 seconds per stock)
- **Large Batches**: Use `--all` for processing all stocks, includes progress indicators

## Database Schema

The enhanced stocks table includes:
- Basic fields: symbol, name, price, market_cap, sector, industry, etc.
- Enhanced fields: exchange, volumes, 52-week ranges, dividends, price targets
