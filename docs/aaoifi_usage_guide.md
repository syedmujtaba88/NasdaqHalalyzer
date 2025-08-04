# AAOIFI Islamic Finance Screening - Usage Guide

## Quick Start Examples

### 1. Screen a Single Stock (e.g., Apple)
```sql
-- Get comprehensive AAOIFI screening for AAPL
SELECT * FROM perform_aaoifi_screening('AAPL');

-- Results will show:
-- - overall_status: 'halal'/'haram'/'doubtful'
-- - debt_ratio: 15.23% (must be ≤33%)
-- - interest_income_ratio: 2.1% (must be ≤5%)  
-- - interest_expense_ratio: 1.8% (must be ≤5%)
-- - cash_ratio: 25.4% (must be ≤33%)
-- - business_category: 'permissible'
-- - compliance_summary: Detailed explanation
```

### 2. Find All Halal Investment Opportunities
```sql
-- Get top halal stocks ranked by market cap
SELECT 
    symbol, 
    name, 
    sector, 
    industry,
    marketCap,
    debt_ratio,
    interest_income_ratio
FROM v_halal_stocks 
ORDER BY marketCap DESC 
LIMIT 20;
```

### 3. Run Complete Portfolio Screening
```sql
-- Screen your entire portfolio
SELECT * FROM run_batch_aaoifi_screening(500);

-- Results summary:
-- processed_symbols: 500
-- halal_count: 180
-- haram_count: 250  
-- doubtful_count: 60
-- pending_count: 10
```

### 4. Investment Research Queries

#### Find Conservative Halal Stocks (Strict Criteria)
```sql
SELECT 
    symbol, 
    name,
    debt_ratio,
    interest_income_ratio,
    cash_ratio
FROM v_aaoifi_screening_results 
WHERE overall_status = 'halal'
    AND debt_ratio <= 20          -- Extra conservative (vs 33% max)
    AND interest_income_ratio <= 2 -- Extra conservative (vs 5% max)
    AND cash_ratio <= 25          -- Extra conservative (vs 33% max)
ORDER BY debt_ratio ASC;
```

#### Technology Sector Halal Screening
```sql
SELECT 
    symbol,
    name,
    overall_status,
    debt_ratio,
    compliance_notes
FROM v_aaoifi_screening_results 
WHERE sector = 'Technology'
    AND overall_status IN ('halal', 'doubtful')
ORDER BY debt_ratio ASC;
```

#### Income Purification Calculator
```sql
-- Find investments requiring income purification
SELECT 
    symbol,
    name,
    purification_percentage,
    'Donate ' || ROUND(purification_percentage, 2) || '% of gains to charity' as purification_advice
FROM v_purification_required
WHERE purification_percentage > 0
ORDER BY purification_percentage DESC;
```

### 5. Monitoring and Alerts

#### Track Compliance Status Changes
```sql
-- Monitor stocks that may have changed status
SELECT 
    symbol,
    overall_status,
    debt_ratio,
    interest_income_ratio,
    last_updated,
    compliance_notes
FROM sharia_screening 
WHERE last_updated >= CURRENT_DATE - INTERVAL '7 days'
    AND overall_status = 'doubtful'
ORDER BY last_updated DESC;
```

#### Sector Analysis
```sql
-- Analyze halal distribution by sector
SELECT 
    s.sector,
    COUNT(*) as total_stocks,
    COUNT(CASE WHEN ss.overall_status = 'halal' THEN 1 END) as halal_stocks,
    COUNT(CASE WHEN ss.overall_status = 'haram' THEN 1 END) as haram_stocks,
    ROUND(
        COUNT(CASE WHEN ss.overall_status = 'halal' THEN 1 END) * 100.0 / COUNT(*), 2
    ) as halal_percentage
FROM sharia_screening ss
JOIN stocks s ON ss.symbol = s.symbol
GROUP BY s.sector
ORDER BY halal_percentage DESC;
```

## Advanced Islamic Finance Features

### Custom Screening Criteria
```sql
-- Create custom screening for ultra-conservative investors
SELECT 
    symbol,
    name,
    debt_ratio,
    interest_income_ratio,
    'ULTRA-CONSERVATIVE HALAL' as investment_grade
FROM v_aaoifi_screening_results
WHERE overall_status = 'halal'
    AND debt_ratio <= 15           -- Stricter than AAOIFI 33%
    AND interest_income_ratio <= 1 -- Stricter than AAOIFI 5%
    AND business_category = 'permissible'
    AND sector NOT IN ('Finance', 'Real Estate') -- Additional restrictions
ORDER BY debt_ratio ASC;
```

### Diversified Halal Portfolio Builder
```sql
-- Build diversified halal portfolio across sectors
WITH sector_halal AS (
    SELECT 
        symbol, name, sector, debt_ratio, interest_income_ratio,
        ROW_NUMBER() OVER (PARTITION BY sector ORDER BY debt_ratio ASC) as sector_rank
    FROM v_halal_stocks
    WHERE sector NOT IN ('Finance') -- Exclude finance sector
)
SELECT 
    symbol, 
    name, 
    sector,
    debt_ratio,
    interest_income_ratio,
    'Top halal stock in ' || sector as recommendation
FROM sector_halal 
WHERE sector_rank <= 2 -- Top 2 halal stocks per sector
ORDER BY sector, debt_ratio ASC;
```

### Income Purification Calculator for Investors
```sql
-- Calculate exact purification amount for your investment
-- Example: You invested $10,000 in a stock with 3% purification requirement
SELECT 
    symbol,
    name,
    purification_percentage,
    -- Calculate purification on $10,000 investment
    ROUND(10000 * (purification_percentage / 100), 2) as purification_amount_usd,
    'Donate $' || ROUND(10000 * (purification_percentage / 100), 2) || ' to charity annually' as purification_instruction
FROM v_purification_required
WHERE symbol = 'AAPL'; -- Replace with your stock
```

## Integration with Existing Views

### Combine with Growth Analysis
```sql
-- Find halal stocks with strong growth potential
SELECT 
    gr.symbol,
    s.name,
    gr.growth_1y_pct,
    gr.growth_3y_pct, 
    gr.cagr_5y,
    ss.debt_ratio,
    ss.overall_status
FROM growth_rates gr
JOIN sharia_screening ss ON gr.symbol = ss.symbol
JOIN stocks s ON gr.symbol = s.symbol
WHERE ss.overall_status = 'halal'
    AND gr.growth_1y_pct > 15     -- Good 1-year growth
    AND gr.cagr_5y > 10          -- Consistent long-term growth
ORDER BY gr.cagr_5y DESC;
```

### Halal + Technical Analysis
```sql
-- Combine Sharia compliance with daily returns analysis
SELECT 
    dr.symbol,
    s.name,
    AVG(dr.return_percentage) as avg_daily_return,
    ss.overall_status,
    ss.debt_ratio,
    ss.compliance_notes
FROM daily_returns dr
JOIN sharia_screening ss ON dr.symbol = ss.symbol  
JOIN stocks s ON dr.symbol = s.symbol
WHERE dr.trade_date >= CURRENT_DATE - INTERVAL '6 months'
    AND ss.overall_status = 'halal'
GROUP BY dr.symbol, s.name, ss.overall_status, ss.debt_ratio, ss.compliance_notes
HAVING AVG(dr.return_percentage) > 0.1 -- Positive average returns
ORDER BY avg_daily_return DESC;
```

## Best Practices for Islamic Investors

1. **Regular Monitoring**: Re-run screening quarterly as financial ratios change
2. **Income Purification**: Always purify any non-halal income portion  
3. **Scholar Consultation**: Review 'doubtful' stocks with qualified Islamic finance scholars
4. **Diversification**: Spread investments across halal sectors and geographies
5. **Long-term Focus**: Islamic investing emphasizes long-term wealth building over speculation

## AAOIFI Compliance Notes

This system implements:
- ✅ AAOIFI Sharia Standard No. 21 (Financial Papers)
- ✅ Industry standard 33% debt threshold
- ✅ 5% interest income/expense thresholds  
- ✅ Business activity screening
- ✅ Income purification calculations
- ✅ Automated compliance monitoring
