# NASDAQ Dividends Table Schema Design

## API Endpoint

### Dividends API
```
https://api.nasdaq.com/api/quote/{SYMBOL}/dividends?assetclass=stocks
```
**Purpose**: Historical dividend data for individual stocks
**Usage**: Track dividend payment history, calculate yields, and analyze dividend trends

## Data Structure Analysis

The API returns two types of dividend data:
1. **Summary Data**: Current dividend metrics (header values)
2. **Historical Data**: Complete dividend payment history (rows)

## Field Mapping Analysis

### Summary Fields (Header Values)
| JSON Field | DB Column | Data Type | Notes |
|------------|-----------|-----------|--------|
| `exDividendDate` | `current_ex_dividend_date` | DATE | Current/upcoming ex-dividend date |
| `dividendPaymentDate` | `current_payment_date` | DATE | Current/upcoming payment date |
| `yield` | `current_yield_pct` | DECIMAL(8,4) | Current dividend yield as percentage |
| `annualizedDividend` | `current_annualized_dividend` | DECIMAL(10,4) | Current annual dividend amount |
| `payoutRatio` | `payout_ratio` | DECIMAL(8,4) | P/E ratio (payout ratio) |

### Historical Dividend Records
| JSON Field | DB Column | Data Type | Notes |
|------------|-----------|-----------|--------|
| `symbol` | `symbol` | VARCHAR(20) | Stock symbol (foreign key) |
| `exOrEffDate` | `ex_date` | DATE | Ex-dividend date |
| `type` | `dividend_type` | VARCHAR(20) | Type of dividend (Cash, Stock, etc.) |
| `amount` | `amount` | DECIMAL(10,4) | Dividend amount per share |
| `declarationDate` | `declaration_date` | DATE | Date dividend was declared |
| `recordDate` | `record_date` | DATE | Record date for dividend eligibility |
| `paymentDate` | `payment_date` | DATE | Actual payment date |
| `currency` | `currency` | VARCHAR(3) | Currency code (USD, etc.) |

## Table Design Strategy

### Option 1: Single Dividends Table (Recommended)
- Store only historical dividend records
- Use aggregation queries for current metrics
- Cleaner, normalized design

### Option 2: Two Tables
- `dividend_summary`: Current dividend metrics
- `dividend_history`: Historical records
- More storage, potential data duplication

**Decision**: Use Option 1 for better normalization and data integrity.

## Data Type Decisions

### 1. Dividend Amount
- **Source**: `"$0.01"`, `"$0.16"` (string with $ prefix)
- **Target**: `DECIMAL(10,4)`
- **Reasoning**: Supports precise dividend amounts with 4 decimal places

### 2. Dates
- **Source**: `"06/11/2025"`, `"05/28/2025"` (MM/dd/yyyy format)
- **Target**: `DATE`
- **Reasoning**: Standard date storage, easy for queries and calculations

### 3. Yield Percentage
- **Source**: `"0.02%"` (string with % suffix)
- **Target**: `DECIMAL(8,4)`
- **Reasoning**: Store as percentage value (0.02 for 0.02%)

### 4. Currency
- **Source**: `"USD"` (3-letter code)
- **Target**: `VARCHAR(3)`
- **Reasoning**: Standard ISO currency codes

## Sample Data Patterns

### API Response Structure
```json
{
  "exDividendDate": "06/11/2025",           // → 2025-06-11
  "dividendPaymentDate": "07/03/2025",      // → 2025-07-03
  "yield": "0.02%",                         // → 0.02
  "annualizedDividend": "0.04",             // → 0.04
  "payoutRatio": "22.89",                   // → 22.89
  "dividends": {
    "rows": [
      {
        "exOrEffDate": "06/11/2025",         // → 2025-06-11
        "type": "Cash",                      // → "Cash"
        "amount": "$0.01",                   // → 0.01
        "declarationDate": "05/28/2025",     // → 2025-05-28
        "recordDate": "06/11/2025",          // → 2025-06-11
        "paymentDate": "07/03/2025",         // → 2025-07-03
        "currency": "USD"                    // → "USD"
      }
    ]
  }
}
```

## Data Quality Considerations

### Date Parsing
- **Format**: MM/dd/yyyy → yyyy-mm-dd
- **Validation**: Ensure valid dates
- **Null handling**: Handle missing dates appropriately

### Amount Processing
- **Cleaning**: Remove "$" prefix
- **Precision**: Maintain 4 decimal places for accuracy
- **Validation**: Ensure positive amounts

### Data Relationships
- **Foreign Key**: Link to stocks table via symbol
- **Integrity**: Ensure dividend records exist only for valid stocks

## Performance Optimizations

### Indexes
1. **Primary Key**: Composite (symbol, ex_date) for uniqueness
2. **Symbol Index**: Fast lookup by stock symbol
3. **Date Indexes**: For time-based queries
4. **Amount Index**: For dividend yield calculations

### Query Patterns
- Historical dividends by symbol
- Dividend payments by date range
- Yield calculations and trends
- Dividend growth analysis

## Data Processing Notes

### Historical Records Processing
1. **Symbol**: Extract from API call parameter
2. **Dates**: Parse MM/dd/yyyy format to DATE
3. **Amount**: Remove "$" prefix, convert to decimal
4. **Type**: Store as-is (typically "Cash")
5. **Currency**: Store as-is (typically "USD")

### Calculated Fields (From Historical Data)
- **Annual Dividend**: SUM of last 4 quarters
- **Dividend Growth**: Year-over-year comparison
- **Payment Frequency**: Quarterly, Monthly, etc.
- **Yield**: (Annual Dividend / Current Price) * 100

## Integration with Stocks Table

### Relationship
```sql
-- Foreign key relationship
ALTER TABLE dividends 
ADD CONSTRAINT fk_dividends_symbol 
FOREIGN KEY (symbol) REFERENCES stocks(symbol);
```

### Join Patterns
```sql
-- Get dividend yield for all stocks
SELECT 
    s.symbol,
    s.name,
    s.price,
    s.current_yield,
    SUM(d.amount) as annual_dividend_calculated
FROM stocks s
LEFT JOIN dividends d ON s.symbol = d.symbol 
WHERE d.ex_date >= CURRENT_DATE - INTERVAL '1 year'
GROUP BY s.symbol, s.name, s.price, s.current_yield;
```

## Future Enhancements

1. **Dividend Calendar**: Track upcoming ex-dates and payment dates
2. **Yield Analysis**: Historical yield trends and comparisons
3. **Dividend Aristocrats**: Identify stocks with consistent dividend growth
4. **Payment Schedules**: Track frequency and regularity of payments
5. **Special Dividends**: Handle one-time and special dividend payments
