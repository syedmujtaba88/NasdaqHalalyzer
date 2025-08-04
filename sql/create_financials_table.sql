-- ==================================================================
-- NasdaqHalalyzer - Financials Table Creation Script
-- ==================================================================
-- Purpose: Create unified financials table for all four financial reports
--          Supports both annual and quarterly data in single structure
-- Reports: Income Statement, Balance Sheet, Cash Flow, Financial Ratios
-- APIs: /api/company/{symbol}/financials?frequency=1 (annual)
--       /api/company/{symbol}/financials?frequency=2 (quarterly)
-- ==================================================================

-- Switch to NasdaqHalalyzer schema
SET search_path TO "NasdaqHalalyzer";

-- ==================================================================
-- 1. Create ENUM types for data categorization
-- ==================================================================

-- Report type enumeration
CREATE TYPE report_type_enum AS ENUM (
    'income_statement',
    'balance_sheet', 
    'cash_flow',
    'financial_ratios'
);

-- Frequency type enumeration  
CREATE TYPE frequency_type_enum AS ENUM (
    'annual',
    'quarterly'
);

-- ==================================================================
-- 2. Create the main financials table
-- ==================================================================

CREATE TABLE financials (
    -- Primary identification
    financial_id BIGSERIAL PRIMARY KEY,
    
    -- Company and report identification
    symbol VARCHAR(10) NOT NULL,
    report_type report_type_enum NOT NULL,
    frequency_type frequency_type_enum NOT NULL,
    period_ending DATE NOT NULL,
    
    -- Financial data
    line_item VARCHAR(100) NOT NULL,
    amount NUMERIC(18,2), -- Parsed numeric value
    amount_string VARCHAR(50), -- Original string representation
    display_order INTEGER DEFAULT 0,
    
    -- Metadata
    data_source VARCHAR(50) DEFAULT 'nasdaq_api',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Foreign key constraint
    CONSTRAINT fk_financials_symbol 
        FOREIGN KEY (symbol) REFERENCES stocks(symbol) 
        ON DELETE CASCADE ON UPDATE CASCADE,
    
    -- Unique constraint to prevent duplicates
    CONSTRAINT uq_financials_unique 
        UNIQUE (symbol, report_type, frequency_type, period_ending, line_item)
);

-- ==================================================================
-- 3. Create indexes for optimal query performance
-- ==================================================================

-- Primary access patterns
CREATE INDEX idx_financials_symbol_report_period 
    ON financials (symbol, report_type, frequency_type, period_ending);

CREATE INDEX idx_financials_symbol_lineitem_period 
    ON financials (symbol, line_item, period_ending);

CREATE INDEX idx_financials_report_lineitem_period 
    ON financials (report_type, line_item, period_ending);

-- Time-based queries
CREATE INDEX idx_financials_period_ending 
    ON financials (period_ending DESC);

-- Line item analysis
CREATE INDEX idx_financials_lineitem 
    ON financials (line_item);

-- Metadata queries
CREATE INDEX idx_financials_created_at 
    ON financials (created_at);

-- ==================================================================
-- 4. Create analytical views
-- ==================================================================

-- View: Latest financials for each company and report type
CREATE VIEW v_latest_financials AS
SELECT DISTINCT ON (symbol, report_type, frequency_type)
    symbol,
    report_type,
    frequency_type,
    period_ending,
    line_item,
    amount,
    amount_string,
    display_order
FROM financials
ORDER BY symbol, report_type, frequency_type, period_ending DESC, display_order;

-- View: Income statement metrics only
CREATE VIEW v_income_statement AS
SELECT 
    symbol,
    frequency_type,
    period_ending,
    line_item,
    amount,
    amount_string,
    display_order,
    created_at
FROM financials
WHERE report_type = 'income_statement'
ORDER BY symbol, frequency_type, period_ending DESC, display_order;

-- View: Balance sheet metrics only  
CREATE VIEW v_balance_sheet AS
SELECT 
    symbol,
    frequency_type, 
    period_ending,
    line_item,
    amount,
    amount_string,
    display_order,
    created_at
FROM financials
WHERE report_type = 'balance_sheet'
ORDER BY symbol, frequency_type, period_ending DESC, display_order;

-- View: Cash flow metrics only
CREATE VIEW v_cash_flow AS
SELECT 
    symbol,
    frequency_type,
    period_ending, 
    line_item,
    amount,
    amount_string,
    display_order,
    created_at
FROM financials
WHERE report_type = 'cash_flow'
ORDER BY symbol, frequency_type, period_ending DESC, display_order;

-- View: Financial ratios only
CREATE VIEW v_financial_ratios AS
SELECT 
    symbol,
    frequency_type,
    period_ending,
    line_item,
    amount,
    amount_string,
    display_order,
    created_at
FROM financials
WHERE report_type = 'financial_ratios'
ORDER BY symbol, frequency_type, period_ending DESC, display_order;

-- ==================================================================
-- 5. Create utility functions
-- ==================================================================

-- Function: Calculate year-over-year growth rate
CREATE OR REPLACE FUNCTION calculate_yoy_growth(
    p_symbol VARCHAR(10),
    p_line_item VARCHAR(100),
    p_report_type report_type_enum,
    p_frequency frequency_type_enum
) RETURNS TABLE (
    period_ending DATE,
    current_amount NUMERIC(18,2),
    previous_amount NUMERIC(18,2),
    growth_rate NUMERIC(10,4)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        f.period_ending,
        f.amount as current_amount,
        LAG(f.amount) OVER (ORDER BY f.period_ending) as previous_amount,
        CASE 
            WHEN LAG(f.amount) OVER (ORDER BY f.period_ending) IS NOT NULL 
                 AND LAG(f.amount) OVER (ORDER BY f.period_ending) != 0
            THEN ((f.amount - LAG(f.amount) OVER (ORDER BY f.period_ending)) / 
                  LAG(f.amount) OVER (ORDER BY f.period_ending)) * 100
            ELSE NULL
        END as growth_rate
    FROM financials f
    WHERE f.symbol = p_symbol
      AND f.line_item = p_line_item  
      AND f.report_type = p_report_type
      AND f.frequency_type = p_frequency
      AND f.amount IS NOT NULL
    ORDER BY f.period_ending;
END;
$$ LANGUAGE plpgsql;

-- Function: Get financial summary for a specific period
CREATE OR REPLACE FUNCTION get_financial_summary(
    p_symbol VARCHAR(10),
    p_period_ending DATE,
    p_frequency frequency_type_enum
) RETURNS TABLE (
    report_type report_type_enum,
    line_item VARCHAR(100),
    amount NUMERIC(18,2),
    amount_string VARCHAR(50)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        f.report_type,
        f.line_item,
        f.amount,
        f.amount_string
    FROM financials f
    WHERE f.symbol = p_symbol
      AND f.period_ending = p_period_ending
      AND f.frequency_type = p_frequency
    ORDER BY f.report_type, f.display_order;
END;
$$ LANGUAGE plpgsql;

-- Function: Parse financial amount string to numeric
CREATE OR REPLACE FUNCTION parse_financial_amount(amount_str VARCHAR(50)) 
RETURNS NUMERIC(18,2) AS $$
DECLARE
    cleaned_str VARCHAR(50);
    result NUMERIC(18,2);
BEGIN
    -- Handle null or empty values
    IF amount_str IS NULL OR amount_str = '' OR amount_str = '--' THEN
        RETURN NULL;
    END IF;
    
    -- Remove dollar signs, commas, and whitespace
    cleaned_str := TRIM(REPLACE(REPLACE(REPLACE(amount_str, '$', ''), ',', ''), ' ', ''));
    
    -- Handle percentage values (for ratios)
    IF cleaned_str LIKE '%\%%' THEN
        cleaned_str := REPLACE(cleaned_str, '%', '');
        BEGIN
            result := cleaned_str::NUMERIC(18,2);
            RETURN result;
        EXCEPTION WHEN OTHERS THEN
            RETURN NULL;
        END;
    END IF;
    
    -- Handle negative values in parentheses
    IF cleaned_str LIKE '(%' AND cleaned_str LIKE '%)' THEN
        cleaned_str := '-' || TRIM(REPLACE(REPLACE(cleaned_str, '(', ''), ')', ''));
    END IF;
    
    -- Convert to numeric
    BEGIN
        result := cleaned_str::NUMERIC(18,2);
        RETURN result;
    EXCEPTION WHEN OTHERS THEN
        -- If conversion fails, return NULL
        RETURN NULL;
    END;
END;
$$ LANGUAGE plpgsql;

-- Function: Update amount from amount_string
CREATE OR REPLACE FUNCTION update_financial_amounts() 
RETURNS INTEGER AS $$
DECLARE
    update_count INTEGER;
BEGIN
    UPDATE financials 
    SET amount = parse_financial_amount(amount_string),
        updated_at = CURRENT_TIMESTAMP
    WHERE amount IS NULL AND amount_string IS NOT NULL;
    
    GET DIAGNOSTICS update_count = ROW_COUNT;
    RETURN update_count;
END;
$$ LANGUAGE plpgsql;

-- ==================================================================
-- 6. Create trigger for automatic timestamp updates
-- ==================================================================

CREATE OR REPLACE FUNCTION update_financials_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_financials_updated_at
    BEFORE UPDATE ON financials
    FOR EACH ROW
    EXECUTE FUNCTION update_financials_timestamp();

-- ==================================================================
-- 7. Insert sample data validation records
-- ==================================================================

-- Insert sample records to validate structure (using NVDA data)
INSERT INTO financials (
    symbol, report_type, frequency_type, period_ending, 
    line_item, amount_string, display_order
) VALUES
-- Income Statement - Annual samples
('NVDA', 'income_statement', 'annual', '2025-01-26', 'Total Revenue', '$130,497,000', 1),
('NVDA', 'income_statement', 'annual', '2025-01-26', 'Cost of Revenue', '$32,639,000', 2),
('NVDA', 'income_statement', 'annual', '2025-01-26', 'Gross Profit', '$97,858,000', 3),
('NVDA', 'income_statement', 'annual', '2025-01-26', 'Net Income', '$72,880,000', 18),

-- Balance Sheet - Annual samples  
('NVDA', 'balance_sheet', 'annual', '2025-01-26', 'Total Assets', '$111,601,000', 14),
('NVDA', 'balance_sheet', 'annual', '2025-01-26', 'Total Liabilities', '$32,274,000', 25),
('NVDA', 'balance_sheet', 'annual', '2025-01-26', 'Total Equity', '$79,327,000', 30),

-- Cash Flow - Annual samples
('NVDA', 'cash_flow', 'annual', '2025-01-26', 'Net Cash Flow-Operating', '$64,089,000', 9),
('NVDA', 'cash_flow', 'annual', '2025-01-26', 'Net Cash Flows-Investing', '-$20,421,000', 14),
('NVDA', 'cash_flow', 'annual', '2025-01-26', 'Net Cash Flows-Financing', '-$42,359,000', 19),

-- Financial Ratios - Annual samples
('NVDA', 'financial_ratios', 'annual', '2025-01-26', 'Current Ratio', '443.98515%', 3),
('NVDA', 'financial_ratios', 'annual', '2025-01-26', 'Gross Margin', '74.9887%', 7),
('NVDA', 'financial_ratios', 'annual', '2025-01-26', 'Profit Margin', '55.84803%', 11),

-- Quarterly samples for comparison
('NVDA', 'income_statement', 'quarterly', '2025-04-27', 'Total Revenue', '$44,062,000', 1),
('NVDA', 'income_statement', 'quarterly', '2025-04-27', 'Net Income', '$18,775,000', 18);

-- ==================================================================
-- 8. Update amounts from strings
-- ==================================================================

-- Parse all amount strings to numeric values
SELECT update_financial_amounts() as records_updated;

-- ==================================================================
-- 9. Create summary statistics view
-- ==================================================================

CREATE VIEW v_financials_summary AS
SELECT 
    COUNT(*) as total_records,
    COUNT(DISTINCT symbol) as unique_symbols,
    COUNT(DISTINCT report_type) as report_types,
    MIN(period_ending) as earliest_period,
    MAX(period_ending) as latest_period,
    COUNT(CASE WHEN amount IS NOT NULL THEN 1 END) as records_with_amounts,
    COUNT(CASE WHEN amount IS NULL THEN 1 END) as records_without_amounts
FROM financials;

-- ==================================================================
-- 10. Create data validation queries
-- ==================================================================

-- View: Data quality check
CREATE VIEW v_financials_data_quality AS
SELECT 
    symbol,
    report_type,
    frequency_type,
    period_ending,
    COUNT(*) as line_item_count,
    COUNT(CASE WHEN amount IS NOT NULL THEN 1 END) as parsed_amounts,
    COUNT(CASE WHEN amount IS NULL THEN 1 END) as unparsed_amounts,
    ROUND((COUNT(CASE WHEN amount IS NOT NULL THEN 1 END) * 100.0 / COUNT(*)), 2) as parse_success_rate
FROM financials
GROUP BY symbol, report_type, frequency_type, period_ending
ORDER BY symbol, report_type, frequency_type, period_ending DESC;

-- ==================================================================
-- Display table information
-- ==================================================================

-- Show table structure
\d financials

-- Show sample data
SELECT 
    'Sample Data' as info,
    symbol, 
    report_type, 
    frequency_type, 
    period_ending, 
    line_item, 
    amount, 
    amount_string 
FROM financials 
LIMIT 10;

-- Show summary statistics
SELECT * FROM v_financials_summary;

-- Show data quality metrics
SELECT * FROM v_financials_data_quality;

COMMENT ON TABLE financials IS 'Unified storage for all financial statement data from NASDAQ API - supports Income Statement, Balance Sheet, Cash Flow, and Financial Ratios for both annual and quarterly reporting periods';
COMMENT ON COLUMN financials.symbol IS 'Stock symbol, foreign key to stocks table';
COMMENT ON COLUMN financials.report_type IS 'Type of financial report: income_statement, balance_sheet, cash_flow, financial_ratios';
COMMENT ON COLUMN financials.frequency_type IS 'Reporting frequency: annual or quarterly';
COMMENT ON COLUMN financials.period_ending IS 'End date of the reporting period';
COMMENT ON COLUMN financials.line_item IS 'Name of the financial metric or line item';
COMMENT ON COLUMN financials.amount IS 'Parsed numeric value of the financial amount';
COMMENT ON COLUMN financials.amount_string IS 'Original string representation from API';
COMMENT ON COLUMN financials.display_order IS 'Order for displaying line items within a report';

PRINT 'Financials table creation completed successfully!';
PRINT 'Ready to load data from NASDAQ financial APIs (frequency=1 for annual, frequency=2 for quarterly)';
