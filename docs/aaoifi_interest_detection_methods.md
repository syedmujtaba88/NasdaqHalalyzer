# AAOIFI Interest Income Detection - Standard Accounting Methods

## Problem Statement
The challenge is that companies report interest income differently in their financial statements. Some use explicit "Interest Income" line items, while others bundle it into broader categories.

## Standard Methods for Finding Interest Income

### Method 1: Direct Line Items (Preferred)
Look for explicit interest income line items:
- `Interest Income`
- `Interest and Investment Income`
- `Investment Income`
- `Interest and Other Income`
- `Interest Revenue`

### Method 2: Non-Operating Income Categories
Interest income is often bundled into:
- `Add'l income/expense items` (NASDAQ data format)
- `Other Income (Expense), Net`
- `Non-Operating Income`
- `Other Revenue`
- `Miscellaneous Income`

### Method 3: Calculated Approach
Calculate interest income as the difference between:
- `Earnings Before Interest and Tax (EBIT)` minus `Operating Income`
- This captures non-operating income that typically includes interest

### Method 4: Cash Flow Statement Cross-Reference
Check cash flow statement for:
- `Interest Received`
- `Investment Income Received`
- Cross-reference with income statement timing differences

### Method 5: Financial Ratios Analysis
Use financial ratios table if available:
- `Interest Coverage Ratio` can help validate interest expense
- `Return on Cash` can indicate interest-earning activities

## AAOIFI-Specific Considerations

### Conservative Approach (Recommended)
- If unclear, assume higher interest income (more restrictive)
- Better to be conservative in halal certification
- Include all potential interest-bearing income sources

### Industry-Specific Patterns
1. **Technology Companies**: Usually minimal interest income
2. **Financial Services**: Interest income is primary business (usually haram)
3. **Large Corporates**: May have significant cash investments generating interest
4. **Utilities/Infrastructure**: Often have large cash reserves earning interest

### Materiality Thresholds
- AAOIFI standard: ≤ 5% of total revenue
- If interest income < 1% of revenue, many scholars consider it de minimis
- For ultra-conservative screening, use ≤ 2% threshold

## Implementation in NasdaqHalalyzer

### Current Implementation
```sql
-- Multi-layered approach to find interest income
SELECT COALESCE(amount, 0) FROM financials
WHERE line_item IN (
    'Interest Income',
    'Interest and Investment Income', 
    'Investment Income',
    'Interest and Other Income'
)
-- Fallback to Add'l income/expense items if positive
-- Fallback to EBIT - Operating Income calculation
```

### Validation Queries
```sql
-- Check what line items are actually available
SELECT * FROM discover_financial_line_items('AAPL', 'income_statement');

-- Validate calculation for a specific company
SELECT 
    symbol,
    line_item,
    amount,
    'Method 1: Direct' as detection_method
FROM financials 
WHERE symbol = 'AAPL' 
    AND report_type = 'income_statement'
    AND line_item ILIKE '%interest%';
```

## Quality Assurance

### Red Flags
- Interest income > 10% of revenue (likely calculation error)
- Negative interest income (may be net of interest expense)
- Interest income = 0 for cash-rich companies (may be missed)

### Cross-Validation
1. Compare with industry peers
2. Check multiple reporting periods for consistency
3. Validate against cash flow statement
4. Review financial ratios for reasonableness

## Best Practices for Islamic Investors

### For Individual Screening
- Use the most conservative calculation method
- When in doubt, seek scholar consultation
- Consider purification even for "compliant" companies

### For Fund Management
- Document calculation methodology clearly
- Implement multiple validation layers
- Regular review of screening criteria
- Quarterly re-evaluation of holdings

### For Technology Implementation
- Log all calculation methods used
- Provide transparency in screening results
- Allow for manual override with justification
- Maintain audit trail of decisions
