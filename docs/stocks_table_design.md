# NASDAQ Stocks Table Schema Design

## API Endpoints

### 1. Stock Listing API (Primary Data Source)
```
https://api.nasdaq.com/api/screener/stocks?tableonly=false&limit=25&offset=0&download=true
```
**Purpose**: Bulk stock data for all NASDAQ listed stocks
**Usage**: Initial data population and bulk updates

### 2. Stock Summary API (Detail Enhancement)
```
https://api.nasdaq.com/api/quote/{SYMBOL}/summary?assetclass=stocks
```
**Purpose**: Detailed stock information for individual symbols
**Usage**: Enriching existing stock records with additional data points

## Field Mapping Analysis

### Primary Fields (Stock Listing API)

| JSON Field | DB Column | Data Type | Notes |
|------------|-----------|-----------|--------|
| `symbol` | `symbol` | VARCHAR(20) | Primary key, stock ticker |
| `name` | `name` | TEXT | Company name, can be long |
| `lastsale` | `price` | DECIMAL(15,4) | Remove "$" prefix, store as decimal |
| `marketCap` | `market_cap` | BIGINT | Convert from string to integer |
| `country` | `country` | VARCHAR(100) | Can be empty string |
| `ipoyear` | `ipo_year` | INTEGER | Convert empty string to NULL |
| `sector` | `sector` | VARCHAR(100) | Can be empty string |
| `industry` | `industry` | TEXT | Long descriptions, can be empty |
| `url` | `url` | VARCHAR(500) | NASDAQ URL path |

### Enhanced Fields (Stock Summary API)

| JSON Field | DB Column | Data Type | Notes |
|------------|-----------|-----------|--------|
| `Exchange.value` | `exchange` | VARCHAR(20) | Trading exchange (e.g., "NASDAQ-GS") |
| `OneYrTarget.value` | `one_year_target` | DECIMAL(15,4) | 1-year price target |
| `ShareVolume.value` | `share_volume` | BIGINT | Daily trading volume |
| `AverageVolume.value` | `average_volume` | BIGINT | Average trading volume |
| `PreviousClose.value` | `previous_close` | DECIMAL(15,4) | Previous day closing price |
| `FiftTwoWeekHighLow.value` | `fifty_two_week_high` | DECIMAL(15,4) | 52-week high (parsed from range) |
| `FiftTwoWeekHighLow.value` | `fifty_two_week_low` | DECIMAL(15,4) | 52-week low (parsed from range) |
| `AnnualizedDividend.value` | `annualized_dividend` | DECIMAL(10,4) | Annual dividend amount |
| `ExDividendDate.value` | `ex_dividend_date` | DATE | Ex-dividend date |
| `DividendPaymentDate.value` | `dividend_payment_date` | DATE | Dividend payment date |
| `Yield.value` | `current_yield` | DECIMAL(8,4) | Current dividend yield percentage |

### Overlapping Fields (Already in Base Table)
- `Sector.value` → `sector` (already exists)
- `Industry.value` → `industry` (already exists)  
- `MarketCap.value` → `market_cap` (already exists)

### Discarded Fields (From Both APIs)
- `netchange`, `pctchange`, `volume` (from listing API)
- `TodayHighLow`, `bidAsk` data (real-time data, not for storage)
- `assetClass`, `additionalData` (metadata)

## Data Type Decisions

### 1. Price (lastsale → price)
- **Source**: `"$120.18"` (string with $ prefix)
- **Target**: `DECIMAL(15,4)` 
- **Reasoning**: 
  - Supports high precision for stock prices
  - 15 total digits, 4 decimal places
  - Handles prices from $0.0001 to $99,999,999,999.9999

### 2. Market Cap (marketCap → market_cap)
- **Source**: `"34138899011.00"` (string)
- **Target**: `BIGINT`
- **Reasoning**:
  - Large numbers (trillions possible)
  - Store as cents/basic units for precision
  - BIGINT supports up to 9,223,372,036,854,775,807

### 3. IPO Year (ipoyear → ipo_year)
- **Source**: `"1999"` or `""` (string)
- **Target**: `INTEGER`
- **Reasoning**:
  - Convert empty strings to NULL
  - Year as integer for easy filtering/sorting
  - Supports years from 1800-2100+

### 4. Text Fields
- **symbol**: VARCHAR(20) - Stock symbols are typically 1-10 characters
- **name**: TEXT - Company names can be very long
- **country**: VARCHAR(100) - Country names
- **sector**: VARCHAR(100) - Sector names are typically short
- **industry**: TEXT - Industry descriptions can be very long
- **url**: VARCHAR(500) - URL paths

## Data Quality Considerations

### Empty Values Handling
- **Empty strings**: Common in sector, industry, country, ipoyear
- **Strategy**: Allow NULL values, create conditional indexes
- **Indexes**: Only index non-empty, meaningful values

### Sample Data Patterns

#### Stock Listing API Data
```json
{
  "symbol": "A",
  "name": "Agilent Technologies Inc. Common Stock",
  "lastsale": "$120.18",           // → 120.18
  "marketCap": "34138899011.00",   // → 34138899011
  "country": "United States",      // → "United States"
  "ipoyear": "1999",               // → 1999
  "industry": "Biotechnology: Laboratory Analytical Instruments",
  "sector": "Industrials",
  "url": "/market-activity/stocks/a"
}
```

#### Stock Summary API Data
```json
{
  "Exchange": {"value": "NASDAQ-GS"},              // → "NASDAQ-GS"
  "OneYrTarget": {"value": "$190.00"},             // → 190.00
  "ShareVolume": {"value": "122,316,792"},         // → 122316792
  "AverageVolume": {"value": "196,791,475"},       // → 196791475
  "PreviousClose": {"value": "$173.74"},           // → 173.74
  "FiftTwoWeekHighLow": {"value": "$174.25/$86.62"}, // → 174.25, 86.62
  "MarketCap": {"value": "4,233,400,000,000"},     // → 4233400000000
  "AnnualizedDividend": {"value": "$0.04"},        // → 0.04
  "ExDividendDate": {"value": "Jun 11, 2025"},     // → 2025-06-11
  "DividendPaymentDate": {"value": "Jul 3, 2025"}, // → 2025-07-03
  "Yield": {"value": "0.02%"}                      // → 0.0002 (as decimal)
}
```

### Edge Cases Found

#### From Stock Listing API
```json
{
  "industry": "",    // Empty string → NULL
  "sector": "",      // Empty string → NULL  
  "country": "",     // Empty string → NULL
  "ipoyear": "",     // Empty string → NULL
  "marketCap": "0.00" // Zero market cap → 0
}
```

#### From Stock Summary API
```json
{
  "TodayHighLow": {"value": "N/A"},        // → NULL (ignore N/A values)
  "OneYrTarget": {"value": "N/A"},         // → NULL
  "ExDividendDate": {"value": "N/A"},      // → NULL
  "FiftTwoWeekHighLow": {"value": "$174.25/$86.62"} // → Parse range into two values
}
}
```

## Performance Optimizations

### Indexes Created
1. **Conditional indexes** - Only index meaningful values (non-empty, non-zero)
2. **Sector/Industry** - For filtering by business category
3. **Country** - For geographic analysis
4. **IPO Year** - For historical analysis
5. **Market Cap/Price** - For financial analysis

### Metadata Columns
- `created_at` - When record was inserted
- `updated_at` - When record was last modified (auto-updated via trigger)

## Data Processing Notes

### Stock Listing API Processing
1. **Price**: Remove "$" prefix, convert to decimal
2. **Market Cap**: Convert string to integer
3. **IPO Year**: Convert empty string to NULL, parse year as integer
4. **Empty Strings**: Convert to NULL for better data quality
5. **Symbol**: Use as primary key (should be unique)

### Stock Summary API Processing
1. **Price Fields**: Remove "$" prefix from OneYrTarget, PreviousClose
2. **Volume Fields**: Remove commas from ShareVolume, AverageVolume (e.g., "122,316,792" → 122316792)
3. **Date Fields**: Parse date strings to DATE format (e.g., "Jun 11, 2025" → 2025-06-11)
4. **Percentage Fields**: Convert percentage to decimal (e.g., "0.02%" → 0.0002)
5. **Range Fields**: Parse 52-week high/low range (e.g., "$174.25/$86.62" → 174.25, 86.62)
6. **N/A Values**: Convert "N/A" strings to NULL
7. **Large Numbers**: Handle trillion-scale market caps without commas

## Future Enhancements
- Add data validation constraints
- Add foreign key relationships (sectors, countries tables)
- Add historical price tracking
- Add data source tracking
- Add data freshness indicators
