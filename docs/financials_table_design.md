# Financials Table Design

## Overview
This document outlines the design for a unified financials table that consolidates data from all four financial reports (Income Statement, Balance Sheet, Cash Flow, and Financial Ratios) for both annual and quarterly reporting periods.

## API Endpoints
- **Annual Financials**: `https://api.nasdaq.com/api/company/{symbol}/financials?frequency=1`
- **Quarterly Financials**: `https://api.nasdaq.com/api/company/{symbol}/financials?frequency=2`

## Data Structure Analysis

### Source Data Format
Both APIs return identical JSON structure with the following components:
```json
{
  "data": {
    "symbol": "NVDA",
    "tabs": {
      "incomeStatementTable": "Income Statement",
      "balanceSheetTable": "Balance Sheet", 
      "cashFlowTable": "Cash Flow",
      "financialRatiosTable": "Financial Ratios"
    },
    "incomeStatementTable": {
      "headers": {
        "value1": "Period Ending:",
        "value2": "1/26/2025",
        "value3": "1/28/2024",
        "value4": "1/29/2023",
        "value5": "1/30/2022"
      },
      "rows": [
        {
          "value1": "Total Revenue",
          "value2": "$130,497,000",
          "value3": "$60,922,000",
          "value4": "$26,974,000",
          "value5": "$26,914,000"
        }
      ]
    }
  }
}
```

### Key Differences Between Annual and Quarterly
1. **Period Labels**: Annual uses "Period Ending:", Quarterly uses "Quarterly Ending:"
2. **Time Ranges**: Annual covers 4 years, Quarterly covers recent 4 quarters
3. **Data Values**: Same line items but different amounts reflecting the time period

## Table Design

### Primary Design Goals
1. **Unified Storage**: Single table for all four financial reports
2. **Period Flexibility**: Support both annual and quarterly data
3. **Time Series**: Enable historical trend analysis
4. **Report Separation**: Clear distinction between different financial statements
5. **Scalability**: Easy addition of new symbols and time periods

### Table Schema

#### Core Identification Fields
- `financial_id`: Primary key (BIGSERIAL)
- `symbol`: Stock symbol (VARCHAR(10), foreign key to stocks table)
- `report_type`: Type of financial report (ENUM: 'income_statement', 'balance_sheet', 'cash_flow', 'financial_ratios')
- `frequency_type`: Reporting frequency (ENUM: 'annual', 'quarterly')
- `period_ending`: End date of the reporting period (DATE)

#### Financial Data Fields
- `line_item`: Financial line item name (VARCHAR(100))
- `amount`: Financial amount as numeric value (NUMERIC(18,2))
- `amount_string`: Original string representation (VARCHAR(50))
- `display_order`: Order for display purposes (INTEGER)

#### Metadata Fields
- `data_source`: Source of the data (VARCHAR(50), default: 'nasdaq_api')
- `created_at`: Record creation timestamp (TIMESTAMP)
- `updated_at`: Last update timestamp (TIMESTAMP)

### Financial Line Items by Report Type

#### Income Statement (45+ items)
- Revenue items: Total Revenue, Cost of Revenue, Gross Profit
- Operating expenses: R&D, Sales/General/Admin, Operating Income
- Earnings metrics: EBIT, EBT, Net Income, EPS variations

#### Balance Sheet (35+ items)
- Assets: Current assets, Long-term assets, Total assets
- Liabilities: Current liabilities, Long-term debt, Total liabilities
- Equity: Common stock, Capital surplus, Retained earnings, Total equity

#### Cash Flow (25+ items)
- Operating activities: Net income, Depreciation, Working capital changes
- Investing activities: Capital expenditures, Investments
- Financing activities: Stock transactions, Borrowings, Dividends

#### Financial Ratios (15+ items)
- Liquidity ratios: Current ratio, Quick ratio, Cash ratio
- Profitability ratios: Gross margin, Operating margin, ROE variations

### Data Processing Strategy

#### Value Standardization
1. **Amount Parsing**: Convert string amounts to numeric values
   - Remove dollar signs, commas, and thousands separators
   - Handle negative values (parentheses or minus signs)
   - Convert thousands notation ($130,497,000 → 130497000)
   - Handle percentage values for ratios
   - Store NULL for empty/dash values ("--")

2. **Date Processing**: 
   - Parse period ending dates from headers
   - Standardize date format to YYYY-MM-DD
   - Handle both "1/26/2025" and "4/27/2025" formats

3. **Line Item Standardization**:
   - Normalize line item names for consistency
   - Handle variations in naming across periods
   - Map header rows (like "Operating Expenses") to category indicators

#### Data Quality Considerations
1. **Missing Values**: Handle "--" or empty string values appropriately
2. **Data Validation**: Ensure mathematical relationships (e.g., assets = liabilities + equity)
3. **Duplicate Prevention**: Unique constraints on symbol + report_type + frequency_type + period_ending + line_item
4. **Historical Consistency**: Track changes in line item definitions over time

### Indexing Strategy
1. **Primary Access Patterns**:
   - By symbol and report type
   - By symbol and time period
   - By line item across companies
   - Time series analysis queries

2. **Composite Indexes**:
   - (symbol, report_type, frequency_type, period_ending)
   - (symbol, line_item, period_ending)
   - (report_type, line_item, period_ending)

### Views and Functions

#### Analytical Views
1. **Latest Financials**: Most recent period for each company/report type
2. **Year-over-Year Growth**: Calculated growth rates for key metrics
3. **Comparative Analysis**: Side-by-side comparison across companies
4. **Trend Analysis**: Multi-period progression for specific metrics

#### Utility Functions
1. **Financial Ratio Calculations**: Automated calculation of common ratios
2. **Growth Rate Functions**: YoY and QoQ growth calculations
3. **Data Validation Functions**: Check for data consistency and completeness

### Performance Considerations
1. **Partitioning**: Consider partitioning by report_type or year for large datasets
2. **Archival Strategy**: Archive older data while maintaining recent period performance
3. **Materialized Views**: Pre-calculate common analytical queries
4. **Bulk Loading**: Efficient batch processing for API data loads

### Integration Points
1. **Stocks Table**: Foreign key relationship for company metadata
2. **API Processing**: Standardized ETL pipeline for both annual and quarterly data
3. **Reporting Layer**: Structured data output for financial analysis tools
4. **Data Validation**: Cross-reference with other financial data sources

### Sample Queries

#### Get Latest Annual Income Statement for a Company
```sql
SELECT line_item, amount, period_ending
FROM financials 
WHERE symbol = 'NVDA' 
  AND report_type = 'income_statement' 
  AND frequency_type = 'annual'
ORDER BY period_ending DESC, display_order;
```

#### Compare Revenue Growth Across Multiple Companies
```sql
SELECT symbol, 
       line_item,
       period_ending,
       amount,
       LAG(amount) OVER (PARTITION BY symbol, line_item ORDER BY period_ending) as prev_amount,
       ((amount - LAG(amount) OVER (PARTITION BY symbol, line_item ORDER BY period_ending)) / 
        LAG(amount) OVER (PARTITION BY symbol, line_item ORDER BY period_ending)) * 100 as growth_rate
FROM financials 
WHERE line_item = 'Total Revenue' 
  AND report_type = 'income_statement' 
  AND frequency_type = 'annual';
```

#### Get Complete Financial Picture for Latest Period
```sql
SELECT report_type, line_item, amount, amount_string
FROM financials 
WHERE symbol = 'NVDA' 
  AND frequency_type = 'annual'
  AND period_ending = (
    SELECT MAX(period_ending) 
    FROM financials 
    WHERE symbol = 'NVDA' AND frequency_type = 'annual'
  )
ORDER BY report_type, display_order;
```

## Implementation Notes
1. **Data Loading**: Process both annual and quarterly data in same table structure
2. **Error Handling**: Robust parsing for various data formats and edge cases
3. **Monitoring**: Track data freshness and completeness metrics
4. **Documentation**: Maintain data dictionary for line item definitions and calculations
