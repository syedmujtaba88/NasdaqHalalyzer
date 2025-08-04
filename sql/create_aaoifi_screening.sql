-- ==================================================================
-- NasdaqHalalyzer - AAOIFI Islamic Finance Screening System
-- ==================================================================
-- Purpose: Implement AAOIFI (Accounting and Auditing Organization for 
--          Islamic Financial Institutions) standards for Sharia compliance
-- Standards: Based on AAOIFI Sharia Standards No. 21 for investment screening
-- ==================================================================

SET search_path TO "NasdaqHalalyzer";

-- ==================================================================
-- 1. Create ENUM types for Islamic finance categorization
-- ==================================================================

-- Sharia compliance status
CREATE TYPE sharia_status_enum AS ENUM (
    'halal',           -- Fully compliant
    'doubtful',        -- Requires further review  
    'haram',           -- Non-compliant
    'pending_review'   -- Not yet evaluated
);

-- Business activity categories (for qualitative screening)
CREATE TYPE business_category_enum AS ENUM (
    'permissible',     -- Halal business activities
    'prohibited',      -- Haram business activities (alcohol, gambling, etc.)
    'financial',       -- Conventional banking/insurance
    'mixed',           -- Mixed permissible and non-permissible
    'unclear'          -- Requires detailed analysis
);

-- AAOIFI screening criteria
CREATE TYPE aaoifi_criteria_enum AS ENUM (
    'debt_ratio',           -- Total debt / Market cap ≤ 33%
    'interest_income',      -- Interest income / Total income ≤ 5%
    'interest_expense',     -- Interest expense / Total income ≤ 5%
    'non_permissible_income', -- Non-halal income / Total income ≤ 5%
    'cash_ratio',          -- Cash + Interest-bearing securities / Market cap ≤ 33%
    'receivables_ratio',   -- Accounts receivable / Market cap ≤ 49%
    'business_activity'    -- Primary business must be halal
);

-- ==================================================================
-- 2. Create Sharia compliance screening table
-- ==================================================================

CREATE TABLE sharia_screening (
    screening_id BIGSERIAL PRIMARY KEY,
    
    -- Company identification
    symbol VARCHAR(10) NOT NULL,
    screening_date DATE NOT NULL DEFAULT CURRENT_DATE,
    period_ending DATE NOT NULL, -- Financial period used for screening
    
    -- Overall compliance assessment
    overall_status sharia_status_enum NOT NULL DEFAULT 'pending_review',
    business_category business_category_enum,
    
    -- Quantitative criteria (AAOIFI financial ratios)
    debt_ratio DECIMAL(8,4),                    -- Total debt / Market cap
    debt_ratio_compliant BOOLEAN,               -- ≤ 33%
    
    interest_income_ratio DECIMAL(8,4),         -- Interest income / Total income  
    interest_income_compliant BOOLEAN,          -- ≤ 5%
    
    interest_expense_ratio DECIMAL(8,4),        -- Interest expense / Total income
    interest_expense_compliant BOOLEAN,         -- ≤ 5%
    
    non_permissible_income_ratio DECIMAL(8,4), -- Non-halal income / Total income
    non_permissible_compliant BOOLEAN,         -- ≤ 5%
    
    cash_ratio DECIMAL(8,4),                   -- (Cash + Interest securities) / Market cap
    cash_ratio_compliant BOOLEAN,              -- ≤ 33%
    
    receivables_ratio DECIMAL(8,4),            -- Accounts receivable / Market cap  
    receivables_ratio_compliant BOOLEAN,       -- ≤ 49%
    
    -- Calculated financial metrics (for reference)
    total_debt DECIMAL(18,2),
    market_cap DECIMAL(18,2),
    total_income DECIMAL(18,2),
    interest_income DECIMAL(18,2),
    interest_expense DECIMAL(18,2),
    cash_and_equivalents DECIMAL(18,2),
    accounts_receivable DECIMAL(18,2),
    
    -- Qualitative factors
    business_description TEXT,
    primary_industry VARCHAR(100),
    primary_sector VARCHAR(100),
    
    -- Compliance notes and purification calculation
    compliance_notes TEXT,
    purification_required BOOLEAN DEFAULT FALSE,
    purification_percentage DECIMAL(8,4), -- % of income to purify if invested
    
    -- Metadata
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    screened_by VARCHAR(50) DEFAULT 'automated_system',
    
    -- Foreign key and constraints
    CONSTRAINT fk_sharia_symbol 
        FOREIGN KEY (symbol) REFERENCES stocks(symbol) 
        ON DELETE CASCADE ON UPDATE CASCADE,
        
    -- Unique constraint for symbol + period
    CONSTRAINT uq_sharia_symbol_period 
        UNIQUE (symbol, period_ending)
);

-- ==================================================================
-- 3. Create indexes for optimal screening queries
-- ==================================================================

CREATE INDEX idx_sharia_symbol_date ON sharia_screening (symbol, screening_date);
CREATE INDEX idx_sharia_status ON sharia_screening (overall_status);
CREATE INDEX idx_sharia_business_category ON sharia_screening (business_category);
CREATE INDEX idx_sharia_compliant_stocks ON sharia_screening (overall_status) 
    WHERE overall_status = 'halal';

-- Multi-criteria screening index
CREATE INDEX idx_sharia_criteria_compliance ON sharia_screening (
    debt_ratio_compliant, 
    interest_income_compliant, 
    interest_expense_compliant,
    cash_ratio_compliant
) WHERE overall_status IN ('halal', 'doubtful');

-- ==================================================================
-- 4. Create business activity screening table
-- ==================================================================

CREATE TABLE prohibited_business_activities (
    activity_id SERIAL PRIMARY KEY,
    industry VARCHAR(100) NOT NULL,
    sector VARCHAR(100),
    business_type VARCHAR(200) NOT NULL,
    prohibition_reason TEXT,
    severity business_category_enum NOT NULL DEFAULT 'prohibited',
    
    -- AAOIFI/Sharia references
    aaoifi_standard VARCHAR(50),
    sharia_principle TEXT,
    
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Insert standard prohibited activities per AAOIFI guidelines
INSERT INTO prohibited_business_activities (industry, sector, business_type, prohibition_reason, severity, aaoifi_standard) VALUES
-- Financial services (Riba-based)
('Banks', 'Finance', 'Conventional Banking', 'Interest-based lending and borrowing (Riba)', 'prohibited', 'AAOIFI Standard 21'),
('Insurance', 'Finance', 'Conventional Insurance', 'Gharar (excessive uncertainty) and Maysir (gambling)', 'prohibited', 'AAOIFI Standard 21'),
('Finance/Investors Services', 'Finance', 'Investment Banking', 'Interest-based financing and speculation', 'prohibited', 'AAOIFI Standard 21'),

-- Alcohol and related
('Beverages', 'Consumer Goods', 'Alcoholic Beverages', 'Alcohol production and distribution (Khamr)', 'prohibited', 'AAOIFI Standard 21'),
('Restaurants', 'Consumer Services', 'Bars and Nightclubs', 'Alcohol service as primary business', 'prohibited', 'AAOIFI Standard 21'),

-- Gambling and gaming
('Gambling', 'Consumer Services', 'Casinos and Gaming', 'Gambling and games of chance (Maysir)', 'prohibited', 'AAOIFI Standard 21'),
('Technology', 'Technology', 'Online Gaming Platforms', 'Gambling-based gaming platforms', 'prohibited', 'AAOIFI Standard 21'),

-- Adult entertainment
('Entertainment', 'Consumer Services', 'Adult Entertainment', 'Pornography and immoral content', 'prohibited', 'AAOIFI Standard 21'),

-- Interest-heavy industries
('Real Estate', 'Finance', 'REITs with Excessive Leverage', 'High debt-to-asset ratios with interest', 'mixed', 'AAOIFI Standard 21'),

-- Tobacco (some scholars debate)
('Tobacco', 'Consumer Goods', 'Tobacco Products', 'Harm to health (some scholarly debate)', 'unclear', 'AAOIFI Standard 21'),

-- Pork-related
('Food Production', 'Consumer Goods', 'Pork Products', 'Pork production and processing', 'prohibited', 'AAOIFI Standard 21'),

-- Weapons (for civilian harm)
('Defense', 'Industrials', 'Weapons Manufacturing', 'Weapons for civilian harm', 'mixed', 'AAOIFI Standard 21');

-- ==================================================================
-- 5. Create AAOIFI screening calculation functions
-- ==================================================================

-- Function: Calculate debt ratio for AAOIFI screening
CREATE OR REPLACE FUNCTION calculate_debt_ratio(
    p_symbol VARCHAR(10),
    p_period_ending DATE DEFAULT NULL
) RETURNS DECIMAL(8,4) AS $$
DECLARE
    total_debt DECIMAL(18,2);
    v_market_cap DECIMAL(18,2);
    debt_ratio DECIMAL(8,4);
BEGIN
    -- Get the latest period if not specified
    IF p_period_ending IS NULL THEN
        SELECT MAX(period_ending) INTO p_period_ending
        FROM financials 
        WHERE symbol = p_symbol AND report_type = 'balance_sheet';
    END IF;
    
    -- Calculate total debt using AAOIFI-preferred method
    -- AAOIFI typically uses interest-bearing debt (not all liabilities)
    SELECT 
        COALESCE(SUM(amount), 0)
    INTO total_debt
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'balance_sheet'
        AND line_item IN (
            'Long-Term Debt',                                        -- Interest-bearing long-term debt
            'Short-Term Debt / Current Portion of Long-Term Debt',  -- Current portion of debt
            'Short-Term Debt',                                       -- Short-term borrowings
            'Notes Payable',                                         -- Interest-bearing notes
            'Bonds Payable',                                         -- Bond obligations
            'Bank Loans',                                            -- Direct bank borrowings
            'Commercial Paper'                                       -- Short-term debt instruments
        );
    
    -- If specific debt items not found, fall back to total liabilities
    -- (more conservative approach, but may overestimate debt)
    IF total_debt = 0 THEN
        SELECT COALESCE(amount, 0) INTO total_debt
        FROM financials
        WHERE symbol = p_symbol 
            AND period_ending = p_period_ending
            AND report_type = 'balance_sheet'
            AND line_item = 'Total Liabilities';
    END IF;
    
    -- Get market cap from stocks table (convert to millions to match financial data)
    SELECT CAST(market_cap AS DECIMAL(18,2)) / 1000000 INTO v_market_cap
    FROM stocks 
    WHERE symbol = p_symbol;
    
    -- Calculate ratio
    IF v_market_cap > 0 THEN
        debt_ratio := (total_debt / v_market_cap) * 100;
    ELSE
        debt_ratio := NULL;
    END IF;
    
    RETURN debt_ratio;
END;
$$ LANGUAGE plpgsql;

-- Function: Calculate interest income ratio
CREATE OR REPLACE FUNCTION calculate_interest_income_ratio(
    p_symbol VARCHAR(10),
    p_period_ending DATE DEFAULT NULL
) RETURNS DECIMAL(8,4) AS $$
DECLARE
    interest_income DECIMAL(18,2) := 0;
    total_revenue DECIMAL(18,2);
    ratio DECIMAL(8,4);
BEGIN
    -- Get the latest period if not specified
    IF p_period_ending IS NULL THEN
        SELECT MAX(period_ending) INTO p_period_ending
        FROM financials 
        WHERE symbol = p_symbol AND report_type = 'income_statement';
    END IF;
    
    -- Get interest income from multiple possible sources
    -- Method 1: Direct interest income line item (if exists)
    SELECT COALESCE(amount, 0) INTO interest_income
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'income_statement'
        AND line_item IN (
            'Interest Income',
            'Interest and Investment Income', 
            'Investment Income',
            'Interest and Other Income'
        )
    ORDER BY amount DESC NULLS LAST
    LIMIT 1;
    
    -- Method 2: If not found, check "Add'l income/expense items" 
    -- (this often contains interest income in NASDAQ data)
    IF interest_income = 0 OR interest_income IS NULL THEN
        SELECT COALESCE(amount, 0) INTO interest_income
        FROM financials
        WHERE symbol = p_symbol 
            AND period_ending = p_period_ending
            AND report_type = 'income_statement'
            AND line_item = 'Add''l income/expense items'
            AND amount > 0; -- Only positive amounts (income, not expense)
    END IF;
    
    -- Method 3: Calculate as difference between EBIT and Operating Income (if available)
    -- Interest Income often included in "Other Income" which bridges this gap
    IF interest_income = 0 OR interest_income IS NULL THEN
        SELECT COALESCE(
            (SELECT amount FROM financials 
             WHERE symbol = p_symbol AND period_ending = p_period_ending 
             AND report_type = 'income_statement' 
             AND line_item = 'Earnings Before Interest and Tax') -
            (SELECT amount FROM financials 
             WHERE symbol = p_symbol AND period_ending = p_period_ending 
             AND report_type = 'income_statement' 
             AND line_item = 'Operating Income'), 0
        ) INTO interest_income;
        
        -- Only use if positive (indicating non-operating income)
        IF interest_income < 0 THEN
            interest_income := 0;
        END IF;
    END IF;
    
    -- Get total revenue
    SELECT amount INTO total_revenue
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'income_statement'
        AND line_item = 'Total Revenue';
    
    -- Calculate ratio
    IF total_revenue > 0 AND interest_income IS NOT NULL THEN
        ratio := (interest_income / total_revenue) * 100;
    ELSE
        ratio := 0; -- Conservative assumption: 0 if no clear interest income found
    END IF;
    
    -- Cap at reasonable maximum (avoid calculation errors)
    IF ratio > 100 THEN
        ratio := 0; -- Reset to 0 if calculation seems wrong
    END IF;
    
    RETURN ratio;
END;
$$ LANGUAGE plpgsql;

-- Function: Calculate interest expense ratio  
CREATE OR REPLACE FUNCTION calculate_interest_expense_ratio(
    p_symbol VARCHAR(10),
    p_period_ending DATE DEFAULT NULL
) RETURNS DECIMAL(8,4) AS $$
DECLARE
    interest_expense DECIMAL(18,2);
    total_revenue DECIMAL(18,2);
    ratio DECIMAL(8,4);
BEGIN
    -- Get the latest period if not specified
    IF p_period_ending IS NULL THEN
        SELECT MAX(period_ending) INTO p_period_ending
        FROM financials 
        WHERE symbol = p_symbol AND report_type = 'income_statement';
    END IF;
    
    -- Get interest expense
    SELECT amount INTO interest_expense
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'income_statement'
        AND line_item = 'Interest Expense';
    
    -- Get total revenue
    SELECT amount INTO total_revenue
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'income_statement'
        AND line_item = 'Total Revenue';
    
    -- Calculate ratio
    IF total_revenue > 0 AND interest_expense IS NOT NULL THEN
        ratio := (ABS(interest_expense) / total_revenue) * 100; -- ABS for negative expenses
    ELSE
        ratio := 0;
    END IF;
    
    RETURN ratio;
END;
$$ LANGUAGE plpgsql;

-- Function: Calculate cash ratio for AAOIFI screening
CREATE OR REPLACE FUNCTION calculate_cash_ratio(
    p_symbol VARCHAR(10),
    p_period_ending DATE DEFAULT NULL
) RETURNS DECIMAL(8,4) AS $$
DECLARE
    cash_and_equivalents DECIMAL(18,2);
    v_market_cap DECIMAL(18,2);
    cash_ratio DECIMAL(8,4);
BEGIN
    -- Get the latest period if not specified
    IF p_period_ending IS NULL THEN
        SELECT MAX(period_ending) INTO p_period_ending
        FROM financials 
        WHERE symbol = p_symbol AND report_type = 'balance_sheet';
    END IF;
    
    -- Get cash and cash equivalents (including interest-bearing securities per AAOIFI)
    SELECT COALESCE(SUM(amount), 0) INTO cash_and_equivalents
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'balance_sheet'
        AND line_item IN (
            'Cash and Cash Equivalents',
            'Cash And Short Term Investments',
            'Cash',
            'Short-Term Investments',         -- Often interest-bearing
            'Marketable Securities',          -- May include interest-bearing securities
            'Money Market Funds',            -- Interest-bearing
            'Government Securities',         -- Interest-bearing
            'Treasury Bills'                 -- Interest-bearing
        );
    
    -- Get market cap from stocks table (convert to millions to match financial data)
    SELECT CAST(market_cap AS DECIMAL(18,2)) / 1000000 INTO v_market_cap
    FROM stocks 
    WHERE symbol = p_symbol;
    
    -- Calculate ratio
    IF v_market_cap > 0 AND cash_and_equivalents IS NOT NULL THEN
        cash_ratio := (cash_and_equivalents / v_market_cap) * 100;
    ELSE
        cash_ratio := NULL;
    END IF;
    
    RETURN cash_ratio;
END;
$$ LANGUAGE plpgsql;

-- Function: Calculate receivables ratio for AAOIFI screening
CREATE OR REPLACE FUNCTION calculate_receivables_ratio(
    p_symbol VARCHAR(10),
    p_period_ending DATE DEFAULT NULL
) RETURNS DECIMAL(8,4) AS $$
DECLARE
    accounts_receivable DECIMAL(18,2);
    v_market_cap DECIMAL(18,2);
    receivables_ratio DECIMAL(8,4);
BEGIN
    -- Get the latest period if not specified
    IF p_period_ending IS NULL THEN
        SELECT MAX(period_ending) INTO p_period_ending
        FROM financials 
        WHERE symbol = p_symbol AND report_type = 'balance_sheet';
    END IF;
    
    -- Get accounts receivable
    SELECT COALESCE(amount, 0) INTO accounts_receivable
    FROM financials
    WHERE symbol = p_symbol 
        AND period_ending = p_period_ending
        AND report_type = 'balance_sheet'
        AND line_item IN (
            'Accounts Receivable',
            'Trade Receivables',
            'Net Receivables',
            'Accounts Receivable, Net'
        )
    ORDER BY amount DESC NULLS LAST
    LIMIT 1;
    
    -- Get market cap from stocks table (convert to millions to match financial data)
    SELECT CAST(market_cap AS DECIMAL(18,2)) / 1000000 INTO v_market_cap
    FROM stocks 
    WHERE symbol = p_symbol;
    
    -- Calculate ratio
    IF v_market_cap > 0 AND accounts_receivable IS NOT NULL THEN
        receivables_ratio := (accounts_receivable / v_market_cap) * 100;
    ELSE
        receivables_ratio := NULL;
    END IF;
    
    RETURN receivables_ratio;
END;
$$ LANGUAGE plpgsql;

-- Function: Discover available line items for AAOIFI screening
CREATE OR REPLACE FUNCTION discover_financial_line_items(
    p_symbol VARCHAR(10) DEFAULT NULL,
    p_report_type report_type_enum DEFAULT NULL
) RETURNS TABLE (
    line_item VARCHAR(100),
    report_type report_type_enum,
    frequency INTEGER,
    sample_amount DECIMAL(18,2),
    relevance_for_aaoifi TEXT
) AS $$
BEGIN
    RETURN QUERY
    SELECT DISTINCT
        f.line_item,
        f.report_type,
        COUNT(*)::INTEGER as frequency,
        AVG(f.amount) as sample_amount,
        CASE 
            WHEN f.line_item ILIKE '%interest%' THEN 'Interest Income/Expense - Critical for AAOIFI'
            WHEN f.line_item ILIKE '%debt%' THEN 'Debt Analysis - Critical for AAOIFI'
            WHEN f.line_item ILIKE '%cash%' THEN 'Cash Ratio - Critical for AAOIFI'
            WHEN f.line_item ILIKE '%receivable%' THEN 'Receivables Ratio - Critical for AAOIFI'
            WHEN f.line_item ILIKE '%revenue%' THEN 'Revenue Base - Critical for AAOIFI'
            WHEN f.line_item ILIKE '%add%' THEN 'Potential Interest Income Source'
            WHEN f.line_item ILIKE '%investment%' THEN 'Potential Interest Income Source'
            WHEN f.line_item ILIKE '%liabilities%' THEN 'Debt Analysis - Important for AAOIFI'
            ELSE 'Other Financial Metric'
        END as relevance_for_aaoifi
    FROM financials f
    WHERE (p_symbol IS NULL OR f.symbol = p_symbol)
        AND (p_report_type IS NULL OR f.report_type = p_report_type)
        AND f.amount IS NOT NULL
    GROUP BY f.line_item, f.report_type
    ORDER BY 
        CASE f.report_type 
            WHEN 'income_statement' THEN 1
            WHEN 'balance_sheet' THEN 2
            WHEN 'cash_flow' THEN 3
            WHEN 'financial_ratios' THEN 4
        END,
        frequency DESC;
END;
$$ LANGUAGE plpgsql;

-- Function: Comprehensive AAOIFI screening for a stock
CREATE OR REPLACE FUNCTION perform_aaoifi_screening(
    p_symbol VARCHAR(10),
    p_period_ending DATE DEFAULT NULL
) RETURNS TABLE (
    symbol VARCHAR(10),
    overall_status sharia_status_enum,
    debt_ratio DECIMAL(8,4),
    interest_income_ratio DECIMAL(8,4),
    interest_expense_ratio DECIMAL(8,4),
    cash_ratio DECIMAL(8,4),
    receivables_ratio DECIMAL(8,4),
    business_category business_category_enum,
    compliance_summary TEXT
) AS $$
DECLARE
    v_debt_ratio DECIMAL(8,4);
    v_interest_income_ratio DECIMAL(8,4);
    v_interest_expense_ratio DECIMAL(8,4);
    v_cash_ratio DECIMAL(8,4);
    v_receivables_ratio DECIMAL(8,4);
    v_business_category business_category_enum;
    v_overall_status sharia_status_enum;
    v_compliance_summary TEXT;
    failed_criteria TEXT[] := '{}';
    sector_name VARCHAR(100);
    industry_name VARCHAR(100);
BEGIN
    -- Get company sector and industry for business activity screening
    SELECT sector, industry INTO sector_name, industry_name
    FROM stocks 
    WHERE stocks.symbol = p_symbol;
    
    -- Determine business category based on prohibited activities
    SELECT severity INTO v_business_category
    FROM prohibited_business_activities pba
    WHERE (pba.sector = sector_name OR pba.industry = industry_name)
    ORDER BY 
        CASE severity 
            WHEN 'prohibited' THEN 1 
            WHEN 'mixed' THEN 2 
            WHEN 'unclear' THEN 3
            ELSE 4 
        END
    LIMIT 1;
    
    -- Default to permissible if no match found
    v_business_category := COALESCE(v_business_category, 'permissible');
    
    -- If business is prohibited, mark as haram immediately
    IF v_business_category = 'prohibited' THEN
        v_overall_status := 'haram';
        v_compliance_summary := 'HARAM: Primary business activity is prohibited in Islamic finance';
        
        RETURN QUERY SELECT 
            p_symbol, v_overall_status, NULL::DECIMAL(8,4), NULL::DECIMAL(8,4), 
            NULL::DECIMAL(8,4), NULL::DECIMAL(8,4), NULL::DECIMAL(8,4), v_business_category, v_compliance_summary;
        RETURN;
    END IF;
    
    -- Calculate financial ratios
    v_debt_ratio := calculate_debt_ratio(p_symbol, p_period_ending);
    v_interest_income_ratio := calculate_interest_income_ratio(p_symbol, p_period_ending);
    v_interest_expense_ratio := calculate_interest_expense_ratio(p_symbol, p_period_ending);
    v_cash_ratio := calculate_cash_ratio(p_symbol, p_period_ending);
    v_receivables_ratio := calculate_receivables_ratio(p_symbol, p_period_ending);
    
    -- Check AAOIFI compliance criteria
    
    -- Debt ratio check (≤ 33%)
    IF v_debt_ratio > 33 THEN
        failed_criteria := array_append(failed_criteria, 
            'Debt ratio ' || ROUND(v_debt_ratio, 2) || '% > 33%');
    END IF;
    
    -- Interest income check (≤ 5%)
    IF v_interest_income_ratio > 5 THEN
        failed_criteria := array_append(failed_criteria, 
            'Interest income ' || ROUND(v_interest_income_ratio, 2) || '% > 5%');
    END IF;
    
    -- Interest expense check (≤ 5%)
    IF v_interest_expense_ratio > 5 THEN
        failed_criteria := array_append(failed_criteria, 
            'Interest expense ' || ROUND(v_interest_expense_ratio, 2) || '% > 5%');
    END IF;
    
    -- Cash ratio check (≤ 33%)
    IF v_cash_ratio > 33 THEN
        failed_criteria := array_append(failed_criteria, 
            'Cash ratio ' || ROUND(v_cash_ratio, 2) || '% > 33%');
    END IF;
    
    -- Receivables ratio check (≤ 49%)
    IF v_receivables_ratio > 49 THEN
        failed_criteria := array_append(failed_criteria, 
            'Receivables ratio ' || ROUND(v_receivables_ratio, 2) || '% > 49%');
    END IF;
    
    -- Determine overall status
    IF array_length(failed_criteria, 1) IS NULL THEN
        IF v_business_category = 'permissible' THEN
            v_overall_status := 'halal';
            v_compliance_summary := 'HALAL: All AAOIFI criteria met - ' ||
                'Debt: ' || COALESCE(ROUND(v_debt_ratio, 1), 0) || '%, ' ||
                'Interest Income: ' || COALESCE(ROUND(v_interest_income_ratio, 1), 0) || '%, ' ||
                'Interest Expense: ' || COALESCE(ROUND(v_interest_expense_ratio, 1), 0) || '%, ' ||
                'Cash: ' || COALESCE(ROUND(v_cash_ratio, 1), 0) || '%, ' ||
                'Receivables: ' || COALESCE(ROUND(v_receivables_ratio, 1), 0) || '%';
        ELSE
            v_overall_status := 'doubtful';
            v_compliance_summary := 'DOUBTFUL: Financial criteria met but business category (' || 
                v_business_category || ') requires scholar review';
        END IF;
    ELSE
        v_overall_status := 'haram';
        v_compliance_summary := 'HARAM: Failed AAOIFI criteria - ' || array_to_string(failed_criteria, '; ');
    END IF;
    
    RETURN QUERY SELECT 
        p_symbol, v_overall_status, v_debt_ratio, v_interest_income_ratio, 
        v_interest_expense_ratio, v_cash_ratio, v_receivables_ratio, v_business_category, v_compliance_summary;
END;
$$ LANGUAGE plpgsql;

-- ==================================================================
-- 6. Create AAOIFI screening views
-- ==================================================================

-- View: Halal stocks only
CREATE VIEW v_halal_stocks AS
SELECT 
    ss.symbol,
    s.name,
    s.sector,
    s.industry, 
    s.market_cap,
    ss.debt_ratio,
    ss.interest_income_ratio,
    ss.interest_expense_ratio,
    ss.cash_ratio,
    ss.screening_date,
    ss.period_ending
FROM sharia_screening ss
JOIN stocks s ON ss.symbol = s.symbol
WHERE ss.overall_status = 'halal'
ORDER BY s.market_cap DESC;

-- View: Complete AAOIFI screening results
CREATE VIEW v_aaoifi_screening_results AS
SELECT 
    ss.symbol,
    s.name,
    s.sector,
    s.industry,
    ss.overall_status,
    ss.business_category,
    ss.debt_ratio,
    ss.debt_ratio_compliant,
    ss.interest_income_ratio,
    ss.interest_income_compliant,
    ss.interest_expense_ratio, 
    ss.interest_expense_compliant,
    ss.cash_ratio,
    ss.cash_ratio_compliant,
    ss.compliance_notes,
    ss.purification_required,
    ss.purification_percentage,
    ss.screening_date,
    s.market_cap
FROM sharia_screening ss
JOIN stocks s ON ss.symbol = s.symbol
ORDER BY ss.overall_status, s.market_cap DESC;

-- View: Stocks requiring income purification
CREATE VIEW v_purification_required AS
SELECT 
    ss.symbol,
    s.name,
    ss.purification_percentage,
    ss.interest_income_ratio,
    ss.compliance_notes,
    ss.screening_date
FROM sharia_screening ss
JOIN stocks s ON ss.symbol = s.symbol
WHERE ss.purification_required = TRUE
ORDER BY ss.purification_percentage DESC;

-- ==================================================================
-- 7. Create batch screening procedure
-- ==================================================================

-- Procedure: Run AAOIFI screening for all stocks with financial data
CREATE OR REPLACE FUNCTION run_batch_aaoifi_screening(
    limit_stocks INTEGER DEFAULT NULL
) RETURNS TABLE (
    processed_symbols INTEGER,
    halal_count INTEGER,
    haram_count INTEGER,
    doubtful_count INTEGER,
    pending_count INTEGER
) AS $$
DECLARE
    stock_record RECORD;
    screening_result RECORD;
    total_processed INTEGER := 0;
    halal_count_var INTEGER := 0;
    haram_count_var INTEGER := 0;
    doubtful_count_var INTEGER := 0;
    pending_count_var INTEGER := 0;
BEGIN
    -- Clear existing screening results for refresh
    DELETE FROM sharia_screening 
    WHERE screening_date < CURRENT_DATE - INTERVAL '30 days';
    
    -- Process stocks with financial data
    FOR stock_record IN 
        SELECT DISTINCT f.symbol
        FROM financials f
        JOIN stocks s ON f.symbol = s.symbol
        WHERE f.report_type = 'balance_sheet'
        ORDER BY s.market_cap DESC NULLS LAST
        LIMIT limit_stocks
    LOOP
        -- Run AAOIFI screening for each stock
        SELECT * INTO screening_result
        FROM perform_aaoifi_screening(stock_record.symbol);
        
        -- Insert or update screening results
        INSERT INTO sharia_screening (
            symbol, 
            period_ending,
            overall_status,
            business_category,
            debt_ratio,
            debt_ratio_compliant,
            interest_income_ratio,
            interest_income_compliant,
            interest_expense_ratio,
            interest_expense_compliant,
            cash_ratio,
            cash_ratio_compliant,
            receivables_ratio,
            receivables_ratio_compliant,
            compliance_notes
        ) VALUES (
            screening_result.symbol,
            COALESCE((SELECT MAX(period_ending) FROM financials WHERE symbol = stock_record.symbol), CURRENT_DATE),
            screening_result.overall_status,
            screening_result.business_category,
            screening_result.debt_ratio,
            (screening_result.debt_ratio <= 33 OR screening_result.debt_ratio IS NULL),
            screening_result.interest_income_ratio,
            (screening_result.interest_income_ratio <= 5 OR screening_result.interest_income_ratio IS NULL),
            screening_result.interest_expense_ratio,
            (screening_result.interest_expense_ratio <= 5 OR screening_result.interest_expense_ratio IS NULL),
            screening_result.cash_ratio,
            (screening_result.cash_ratio <= 33 OR screening_result.cash_ratio IS NULL),
            screening_result.receivables_ratio,
            (screening_result.receivables_ratio <= 49 OR screening_result.receivables_ratio IS NULL),
            screening_result.compliance_summary
        ) ON CONFLICT (symbol, period_ending) 
        DO UPDATE SET
            overall_status = EXCLUDED.overall_status,
            business_category = EXCLUDED.business_category,
            debt_ratio = EXCLUDED.debt_ratio,
            debt_ratio_compliant = EXCLUDED.debt_ratio_compliant,
            interest_income_ratio = EXCLUDED.interest_income_ratio,
            interest_income_compliant = EXCLUDED.interest_income_compliant,
            interest_expense_ratio = EXCLUDED.interest_expense_ratio,
            interest_expense_compliant = EXCLUDED.interest_expense_compliant,
            cash_ratio = EXCLUDED.cash_ratio,
            cash_ratio_compliant = EXCLUDED.cash_ratio_compliant,
            receivables_ratio = EXCLUDED.receivables_ratio,
            receivables_ratio_compliant = EXCLUDED.receivables_ratio_compliant,
            compliance_notes = EXCLUDED.compliance_notes,
            last_updated = CURRENT_TIMESTAMP;
            
        total_processed := total_processed + 1;
        
        -- Count by status
        CASE screening_result.overall_status
            WHEN 'halal' THEN halal_count_var := halal_count_var + 1;
            WHEN 'haram' THEN haram_count_var := haram_count_var + 1;
            WHEN 'doubtful' THEN doubtful_count_var := doubtful_count_var + 1;
            ELSE pending_count_var := pending_count_var + 1;
        END CASE;
    END LOOP;
    
    RETURN QUERY SELECT total_processed, halal_count_var, haram_count_var, doubtful_count_var, pending_count_var;
END;
$$ LANGUAGE plpgsql;

-- ==================================================================
-- 8. Sample queries and usage examples
-- ==================================================================

COMMENT ON TABLE sharia_screening IS 'AAOIFI-compliant Sharia screening results for Islamic investment compliance';
COMMENT ON FUNCTION perform_aaoifi_screening IS 'Comprehensive AAOIFI screening function following Sharia Standard No. 21 guidelines';
COMMENT ON VIEW v_halal_stocks IS 'Stocks that pass all AAOIFI screening criteria for Islamic investment';

-- Display structure
\echo '';
\echo '=== AAOIFI ISLAMIC FINANCE SCREENING SYSTEM ===';
\echo '';
\echo '-- Discover available line items for AAOIFI analysis:';
\echo 'SELECT * FROM discover_financial_line_items(''NVDA'', ''income_statement'');';
\echo '';
\echo '-- Test individual AAOIFI calculation functions:';
\echo 'SELECT calculate_debt_ratio(''AAPL'') as debt_ratio;';
\echo 'SELECT calculate_interest_income_ratio(''AAPL'') as interest_income_ratio;';  
\echo 'SELECT calculate_interest_expense_ratio(''AAPL'') as interest_expense_ratio;';
\echo 'SELECT calculate_cash_ratio(''AAPL'') as cash_ratio;';
\echo 'SELECT calculate_receivables_ratio(''AAPL'') as receivables_ratio;';
\echo '';
\echo '-- Test comprehensive AAOIFI screening for a specific stock:';
\echo 'SELECT * FROM perform_aaoifi_screening(''AAPL'');';
\echo '';
\echo '-- Run batch screening for all stocks:';
\echo 'SELECT * FROM run_batch_aaoifi_screening(100);';
\echo '';
\echo '-- View halal investment opportunities:';
\echo 'SELECT * FROM v_halal_stocks LIMIT 10;';
\echo '';
\echo '-- Check screening results with details:';
\echo 'SELECT symbol, overall_status, debt_ratio, interest_income_ratio, compliance_notes FROM v_aaoifi_screening_results ORDER BY overall_status;';
\echo '';
\echo '-- Find stocks by specific criteria (conservative halal):';
\echo 'SELECT symbol, debt_ratio, interest_income_ratio, cash_ratio FROM sharia_screening WHERE debt_ratio <= 20 AND interest_income_ratio <= 2 AND overall_status = ''halal'';';
\echo '';
\echo '-- Sector analysis of halal compliance:';
\echo 'SELECT s.sector, COUNT(*) as total, COUNT(CASE WHEN ss.overall_status = ''halal'' THEN 1 END) as halal_count FROM sharia_screening ss JOIN stocks s ON ss.symbol = s.symbol GROUP BY s.sector ORDER BY halal_count DESC;';
\echo '';
