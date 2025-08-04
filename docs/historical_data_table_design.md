# NASDAQ Historical Data Table Schema Design

## API Endpoint

### Historical Data API
```
https://api.nasdaq.com/api/quote/{SYMBOL}/historical?assetclass=stocks&fromdate=2015-07-26&limit=9999&todate=2025-07-26&random=10
```
**Purpose**: Historical daily stock price data for technical analysis
**Usage**: Track price movements, calculate technical indicators, and perform historical analysis

## Data Structure Analysis

The API returns daily trading data with OHLCV (Open, High, Low, Close, Volume) information:
- **Symbol**: Stock ticker from API call parameter
- **Total Records**: Number of historical records available
- **Trades Table**: Daily price and volume data

## Field Mapping Analysis

### Historical Price Records
| JSON Field | DB Column | Data Type | Notes |
|------------|-----------|-----------|--------|
| `symbol` | `symbol` | VARCHAR(20) | Stock symbol (from API parameter) |
| `date` | `trade_date` | DATE | Trading date |
| `open` | `open_price` | DECIMAL(15,4) | Opening price |
| `high` | `high_price` | DECIMAL(15,4) | Highest price of the day |
| `low` | `low_price` | DECIMAL(15,4) | Lowest price of the day |
| `close` | `close_price` | DECIMAL(15,4) | Closing price |
| `volume` | `volume` | BIGINT | Number of shares traded |

### Data Quality Observations
From the provided sample data:
- **Incomplete Records**: Some records only contain `low` price data
- **Missing Fields**: `date`, `open`, `high`, `close`, `volume` may be missing
- **Price Format**: Prices include "$" prefix that needs removal
- **Data Gaps**: API may return incomplete historical data

## Table Design Strategy

### Primary Approach: Complete OHLCV Table
- Store complete daily trading data
- Handle missing values gracefully
- Use composite primary key (symbol, trade_date)
- Enable technical analysis calculations

### Data Integrity Considerations
- **Missing Data**: Allow NULL values for incomplete records
- **Price Validation**: Ensure logical price relationships (low ≤ open, close ≤ high)
- **Date Validation**: Ensure valid trading dates
- **Volume Validation**: Ensure non-negative volume

## Data Type Decisions

### 1. Price Fields (OHLC)
- **Source**: `"$172.96"`, `"$171.30"` (string with $ prefix)
- **Target**: `DECIMAL(15,4)`
- **Reasoning**: 
  - High precision for accurate price tracking
  - Supports technical analysis calculations
  - Handles penny stocks to high-value stocks

### 2. Trading Date
- **Source**: `"07/26/2025"` (MM/dd/yyyy format expected)
- **Target**: `DATE`
- **Reasoning**: Standard date storage for time-series analysis

### 3. Volume
- **Source**: Trading volume as string or number
- **Target**: `BIGINT`
- **Reasoning**: Large trading volumes require big integer support

### 4. Symbol
- **Source**: API parameter (e.g., "NVDA")
- **Target**: `VARCHAR(20)`
- **Reasoning**: Standard stock symbol format

## Sample Data Patterns

### Expected Complete Record
```json
{
  "date": "07/26/2025",              // → 2025-07-26
  "open": "$173.50",                 // → 173.50
  "high": "$174.25",                 // → 174.25
  "low": "$172.96",                  // → 172.96
  "close": "$173.74",                // → 173.74
  "volume": "122316792"              // → 122316792
}
```

### Actual Sample (Incomplete)
```json
{
  "low": "$172.96"                   // → Only low price available
}
```

## Data Quality Considerations

### Incomplete Records Handling
- **Strategy**: Accept partial data, store available fields
- **Missing Prices**: Store as NULL
- **Missing Volume**: Store as NULL
- **Missing Dates**: Skip record or use API parameter date range

### Price Validation
- **Logical Checks**: Ensure low ≤ high, open/close within range
- **Positive Values**: All prices must be > 0
- **Currency Handling**: Remove "$" prefix consistently

### Date Handling
- **Format**: Parse MM/dd/yyyy to DATE
- **Trading Days**: Consider market holidays and weekends
- **Time Zones**: Assume market time (EST/EDT)

## Performance Optimizations

### Indexes
1. **Primary Key**: Composite (symbol, trade_date) for uniqueness
2. **Symbol Index**: Fast lookup by stock symbol
3. **Date Indexes**: For time-series queries and date ranges
4. **Price Indexes**: For price-based filtering and analysis

### Query Patterns
- Historical price ranges by symbol
- Volume analysis over time periods
- Technical indicator calculations (moving averages, etc.)
- Price change analysis (daily, weekly, monthly)

## Technical Analysis Support

### Built-in Calculations
- **Daily Returns**: (close - previous_close) / previous_close
- **Price Ranges**: high - low
- **Average Prices**: (high + low + close) / 3
- **Volume Weighted Average Price (VWAP)**

### Common Technical Indicators
- **Moving Averages**: 5, 10, 20, 50, 200-day
- **Bollinger Bands**: Price volatility bands
- **RSI**: Relative Strength Index
- **MACD**: Moving Average Convergence Divergence

## Data Processing Notes

### API Response Processing
1. **Symbol Extraction**: Get from API call parameter
2. **Date Parsing**: Handle MM/dd/yyyy format or derive from date range
3. **Price Cleaning**: Remove "$" prefix, convert to decimal
4. **Volume Processing**: Convert string to integer
5. **Null Handling**: Store missing fields as NULL

### Data Validation Rules
- All prices must be positive
- Low price ≤ High price
- Open and Close prices should be between Low and High
- Volume should be non-negative
- Dates should be valid trading days

## Integration with Other Tables

### Relationship with Stocks Table
```sql
-- Foreign key relationship
ALTER TABLE historical_prices 
ADD CONSTRAINT fk_historical_symbol 
FOREIGN KEY (symbol) REFERENCES stocks(symbol);
```

### Join Patterns
```sql
-- Get recent price history with stock info
SELECT 
    s.symbol,
    s.name,
    s.sector,
    h.trade_date,
    h.close_price,
    h.volume
FROM stocks s
JOIN historical_prices h ON s.symbol = h.symbol
WHERE h.trade_date >= CURRENT_DATE - INTERVAL '30 days'
ORDER BY s.symbol, h.trade_date DESC;
```

## Data Retention Strategy

### Storage Considerations
- **Daily Data**: ~252 trading days per year
- **Multi-year History**: Large dataset for active stocks
- **Partitioning**: Consider date-based partitioning for performance

### Archival Strategy
- **Recent Data**: Keep last 2-3 years in primary table
- **Historical Archive**: Move older data to archive tables
- **Aggregation**: Create monthly/yearly summary tables

## Future Enhancements

1. **Real-time Updates**: Integrate with live price feeds
2. **Technical Indicators**: Pre-calculated indicator tables
3. **Price Alerts**: Track price movements and thresholds
4. **Market Analytics**: Correlation analysis between stocks
5. **Data Quality Metrics**: Track completeness and accuracy
6. **Split/Dividend Adjustments**: Handle corporate actions
