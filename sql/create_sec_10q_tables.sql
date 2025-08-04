-- ==================================================================
-- NasdaqHalalyzer - SEC 10-Q Filing Tables Creation Script
-- ==================================================================
-- Purpose: Create comprehensive tables for SEC 10-Q quarterly filing data
--          Replaces NASDAQ API with primary source financial statements
-- Focus: Full financial statements + business segments for AAOIFI analysis
-- Data Source: SEC 10-Q HTML filings via NASDAQ API filing URLs
-- ==================================================================

-- Switch to NasdaqHalalyzer schema
SET search_path TO "NasdaqHalalyzer";

-- ==================================================================
-- 1. Create ENUM types for 10-Q data categorization
-- ==================================================================

-- 10-Q Statement types
CREATE TYPE statement_type_enum AS ENUM (
    'income_statement',
    'balance_sheet', 
    'cash_flow_statement',
    'stockholders_equity',
    'business_segments'
);

-- 10-Q Filing status
CREATE TYPE filing_status_enum AS ENUM (
    'filed',
    'amended', 
    'preliminary',
    'withdrawn'
);

-- Business segment types
CREATE TYPE segment_type_enum AS ENUM (
    'product',
    'service',
    'geographic',
    'customer',
    'operating'
);

-- ==================================================================
-- 2. SEC 10-Q Filing Master Table
-- ==================================================================

CREATE TABLE sec_10q_filings (
    -- Primary identification
    filing_id BIGSERIAL PRIMARY KEY,
    
    -- Company identification
    symbol VARCHAR(10) NOT NULL,
    company_name VARCHAR(200),
    cik VARCHAR(20), -- Central Index Key
    
    -- Filing metadata
    filing_date DATE NOT NULL,
    period_ending DATE NOT NULL,
    fiscal_year INTEGER,
    fiscal_quarter INTEGER CHECK (fiscal_quarter BETWEEN 1 AND 4),
    
    -- SEC filing details
    accession_number VARCHAR(25), -- SEC accession number
    filing_url TEXT,
    document_url TEXT,
    filing_status filing_status_enum DEFAULT 'filed',
    
    -- Processing metadata
    data_extracted BOOLEAN DEFAULT FALSE,
    extraction_date TIMESTAMP,
    extraction_errors TEXT[],
    
    -- Audit fields
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    CONSTRAINT fk_sec_10q_symbol 
        FOREIGN KEY (symbol) REFERENCES stocks(symbol) 
        ON DELETE CASCADE ON UPDATE CASCADE,
    
    CONSTRAINT uq_sec_10q_unique 
        UNIQUE (symbol, period_ending, accession_number)
);

-- ==================================================================
-- 3. SEC 10-Q Financial Statement Details Table
-- ==================================================================

CREATE TABLE sec_10q_financial_details (
    -- Primary identification
    detail_id BIGSERIAL PRIMARY KEY,
    filing_id BIGINT NOT NULL,
    
    -- Statement classification
    statement_type statement_type_enum NOT NULL,
    section_name VARCHAR(100), -- e.g., "Current Assets", "Operating Expenses"
    line_item VARCHAR(150) NOT NULL,
    line_item_order INTEGER DEFAULT 0,
    
    -- Financial data
    current_period_amount NUMERIC(18,2),
    current_period_amount_text VARCHAR(50),
    
    -- Comparative period data (previous quarter/year)
    prior_period_amount NUMERIC(18,2),
    prior_period_amount_text VARCHAR(50),
    prior_period_date DATE,
    
    -- Additional context
    units VARCHAR(20) DEFAULT 'thousands', -- thousands, millions, actual
    notes TEXT, -- Reference to footnotes
    calculation_components TEXT[], -- For calculated fields
    
    -- Audit fields
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    CONSTRAINT fk_sec_10q_details_filing
        FOREIGN KEY (filing_id) REFERENCES sec_10q_filings(filing_id)
        ON DELETE CASCADE,
    
    CONSTRAINT uq_sec_10q_details_unique
        UNIQUE (filing_id, statement_type, line_item)
);

-- ==================================================================
-- 4. SEC 10-Q Business Segments Table
-- ==================================================================

CREATE TABLE sec_10q_business_segments (
    -- Primary identification
    segment_id BIGSERIAL PRIMARY KEY,
    filing_id BIGINT NOT NULL,
    
    -- Segment identification
    segment_name VARCHAR(100) NOT NULL,
    segment_type segment_type_enum NOT NULL,
    segment_description TEXT,
    
    -- Financial metrics
    net_revenues NUMERIC(18,2),
    operating_income NUMERIC(18,2),
    operating_margin_percent NUMERIC(8,4),
    total_assets NUMERIC(18,2),
    capital_expenditures NUMERIC(18,2),
    depreciation_amortization NUMERIC(18,2),
    
    -- Comparative period data
    prior_net_revenues NUMERIC(18,2),
    prior_operating_income NUMERIC(18,2),
    prior_period_date DATE,
    
    -- Growth metrics (calculated)
    revenue_growth_percent NUMERIC(8,4),
    operating_income_growth_percent NUMERIC(8,4),
    
    -- Islamic finance analysis
    business_activity_category VARCHAR(50), -- Technology, Financial Services, etc.
    sharia_compliance_notes TEXT,
    requires_detailed_review BOOLEAN DEFAULT FALSE,
    
    -- Audit fields  
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    -- Constraints
    CONSTRAINT fk_sec_10q_segments_filing
        FOREIGN KEY (filing_id) REFERENCES sec_10q_filings(filing_id)
        ON DELETE CASCADE,
    
    CONSTRAINT uq_sec_10q_segments_unique
        UNIQUE (filing_id, segment_name, segment_type)
);

-- ==================================================================
-- 5. SEC 10-Q Islamic Finance Metrics (AAOIFI Analysis)
-- ==================================================================

CREATE TABLE sec_10q_aaoifi_metrics (
    -- Primary identification
    metrics_id BIGSERIAL PRIMARY KEY,
    filing_id BIGINT NOT NULL,
    
    -- Core AAOIFI ratios data
    total_revenue NUMERIC(18,2),
    
    -- Interest analysis (detailed breakdown)
    interest_income_total NUMERIC(18,2),
    interest_income_investments NUMERIC(18,2),
    interest_income_deposits NUMERIC(18,2),
    interest_income_other NUMERIC(18,2),
    
    interest_expense_total NUMERIC(18,2),
    interest_expense_debt NUMERIC(18,2),
    interest_expense_leases NUMERIC(18,2),
    interest_expense_other NUMERIC(18,2),
    
    -- Other income analysis
    other_income_total NUMERIC(18,2),
    investment_gains_losses NUMERIC(18,2),
    foreign_exchange_gains_losses NUMERIC(18,2),
    other_miscellaneous_income NUMERIC(18,2),
    
    -- Balance sheet items for ratios
    cash_and_cash_equivalents NUMERIC(18,2),
    short_term_investments NUMERIC(18,2),
    total_liquid_assets NUMERIC(18,2),
    
    accounts_receivable_net NUMERIC(18,2),
    total_current_assets NUMERIC(18,2),
    total_assets NUMERIC(18,2),
    
    short_term_debt NUMERIC(18,2),
    long_term_debt NUMERIC(18,2),
    total_debt NUMERIC(18,2),
    total_equity NUMERIC(18,2),
    
    -- Market data for calculations
    shares_outstanding NUMERIC(18,0), -- in actual shares
    market_cap NUMERIC(18,2), -- calculated or provided
    
    -- Calculated AAOIFI ratios
    interest_income_ratio NUMERIC(8,4), -- Interest income / Total revenue
    interest_expense_ratio NUMERIC(8,4), -- Interest expense / Total revenue  
    debt_to_market_cap_ratio NUMERIC(8,4), -- Total debt / Market cap
    cash_to_market_cap_ratio NUMERIC(8,4), -- Liquid assets / Market cap
    receivables_to_market_cap_ratio NUMERIC(8,4), -- Receivables / Market cap
    
    -- Overall compliance assessment
    quantitative_score NUMERIC(5,2), -- 0-100 score
    passes_debt_test BOOLEAN,
    passes_interest_income_test BOOLEAN,
    passes_interest_expense_test BOOLEAN,
    passes_cash_test BOOLEAN,
    passes_receivables_test BOOLEAN,
    overall_aaoifi_compliant BOOLEAN,
    
    -- Analysis metadata
    calculation_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    market_price_used NUMERIC(10,4),
    market_price_date DATE,
    
    -- Constraints
    CONSTRAINT fk_sec_10q_aaoifi_filing
        FOREIGN KEY (filing_id) REFERENCES sec_10q_filings(filing_id)
        ON DELETE CASCADE,
    
    CONSTRAINT uq_sec_10q_aaoifi_unique
        UNIQUE (filing_id)
);

-- ==================================================================
-- 6. Create indexes for optimal query performance
-- ==================================================================

-- Primary access patterns for filings
CREATE INDEX idx_sec_10q_filings_symbol_period 
    ON sec_10q_filings (symbol, period_ending DESC);

CREATE INDEX idx_sec_10q_filings_period_status 
    ON sec_10q_filings (period_ending DESC, filing_status);

CREATE INDEX idx_sec_10q_filings_extraction 
    ON sec_10q_filings (data_extracted, extraction_date);

-- Financial details access patterns
CREATE INDEX idx_sec_10q_details_filing_statement 
    ON sec_10q_financial_details (filing_id, statement_type, line_item_order);

CREATE INDEX idx_sec_10q_details_lineitem 
    ON sec_10q_financial_details (line_item, statement_type);

CREATE INDEX idx_sec_10q_details_section 
    ON sec_10q_financial_details (section_name, line_item);

-- Business segments access patterns
CREATE INDEX idx_sec_10q_segments_filing_type 
    ON sec_10q_business_segments (filing_id, segment_type);

CREATE INDEX idx_sec_10q_segments_name 
    ON sec_10q_business_segments (segment_name, segment_type);

CREATE INDEX idx_sec_10q_segments_revenue 
    ON sec_10q_business_segments (net_revenues DESC) WHERE net_revenues IS NOT NULL;

-- AAOIFI metrics access patterns
CREATE INDEX idx_sec_10q_aaoifi_filing 
    ON sec_10q_aaoifi_metrics (filing_id);

CREATE INDEX idx_sec_10q_aaoifi_compliant 
    ON sec_10q_aaoifi_metrics (overall_aaoifi_compliant, quantitative_score DESC);

CREATE INDEX idx_sec_10q_aaoifi_ratios 
    ON sec_10q_aaoifi_metrics (interest_income_ratio, debt_to_market_cap_ratio);

-- ==================================================================
-- 7. Create analytical views
-- ==================================================================

-- View: Latest 10-Q filings with key metrics
CREATE VIEW v_latest_10q_filings AS
SELECT DISTINCT ON (f.symbol)
    f.filing_id,
    f.symbol,
    f.company_name,
    f.period_ending,
    f.fiscal_year,
    f.fiscal_quarter,
    f.filing_date,
    f.data_extracted,
    a.total_revenue,
    a.interest_income_ratio,
    a.debt_to_market_cap_ratio,
    a.overall_aaoifi_compliant,
    a.quantitative_score
FROM sec_10q_filings f
LEFT JOIN sec_10q_aaoifi_metrics a ON f.filing_id = a.filing_id
WHERE f.filing_status = 'filed'
ORDER BY f.symbol, f.period_ending DESC;

-- View: Income statement summary
CREATE VIEW v_10q_income_statement AS
SELECT 
    f.symbol,
    f.company_name,
    f.period_ending,
    f.fiscal_quarter,
    d.line_item,
    d.current_period_amount,
    d.prior_period_amount,
    d.line_item_order
FROM sec_10q_filings f
JOIN sec_10q_financial_details d ON f.filing_id = d.filing_id
WHERE d.statement_type = 'income_statement'
    AND f.filing_status = 'filed'
ORDER BY f.symbol, f.period_ending DESC, d.line_item_order;

-- View: Balance sheet summary
CREATE VIEW v_10q_balance_sheet AS
SELECT 
    f.symbol,
    f.company_name, 
    f.period_ending,
    f.fiscal_quarter,
    d.line_item,
    d.current_period_amount,
    d.prior_period_amount,
    d.section_name,
    d.line_item_order
FROM sec_10q_filings f
JOIN sec_10q_financial_details d ON f.filing_id = d.filing_id
WHERE d.statement_type = 'balance_sheet'
    AND f.filing_status = 'filed'
ORDER BY f.symbol, f.period_ending DESC, d.line_item_order;

-- View: Business segments analysis
CREATE VIEW v_10q_business_segments AS
SELECT 
    f.symbol,
    f.company_name,
    f.period_ending,
    s.segment_name,
    s.segment_type,
    s.net_revenues,
    s.operating_income,
    s.operating_margin_percent,
    s.revenue_growth_percent,
    s.business_activity_category,
    s.requires_detailed_review,
    -- Calculate revenue percentage
    CASE 
        WHEN a.total_revenue > 0 
        THEN ROUND((s.net_revenues / a.total_revenue) * 100, 2)
        ELSE NULL 
    END as revenue_percentage
FROM sec_10q_filings f
JOIN sec_10q_business_segments s ON f.filing_id = s.filing_id
LEFT JOIN sec_10q_aaoifi_metrics a ON f.filing_id = a.filing_id
WHERE f.filing_status = 'filed'
ORDER BY f.symbol, f.period_ending DESC, s.net_revenues DESC;

-- View: AAOIFI compliance summary
CREATE VIEW v_10q_aaoifi_compliance AS
SELECT 
    f.symbol,
    f.company_name,
    f.period_ending,
    f.fiscal_quarter,
    a.total_revenue,
    a.interest_income_ratio,
    a.interest_expense_ratio,
    a.debt_to_market_cap_ratio,
    a.cash_to_market_cap_ratio,
    a.receivables_to_market_cap_ratio,
    a.quantitative_score,
    a.passes_debt_test,
    a.passes_interest_income_test,
    a.passes_interest_expense_test,
    a.passes_cash_test,
    a.passes_receivables_test,
    a.overall_aaoifi_compliant,
    CASE 
        WHEN a.overall_aaoifi_compliant THEN 'HALAL'
        WHEN a.quantitative_score >= 60 THEN 'QUESTIONABLE'
        ELSE 'HARAM'
    END as islamic_finance_status
FROM sec_10q_filings f
JOIN sec_10q_aaoifi_metrics a ON f.filing_id = a.filing_id
WHERE f.filing_status = 'filed'
ORDER BY f.symbol, f.period_ending DESC;

-- ==================================================================
-- 8. Create utility functions
-- ==================================================================

-- Function: Calculate AAOIFI ratios from financial details
CREATE OR REPLACE FUNCTION calculate_10q_aaoifi_ratios(p_filing_id BIGINT)
RETURNS BOOLEAN AS $$
DECLARE
    v_total_revenue NUMERIC(18,2);
    v_interest_income NUMERIC(18,2) := 0;
    v_interest_expense NUMERIC(18,2) := 0;
    v_total_debt NUMERIC(18,2) := 0;
    v_cash_assets NUMERIC(18,2) := 0;
    v_receivables NUMERIC(18,2) := 0;
    v_market_cap NUMERIC(18,2);
    v_current_price NUMERIC(10,4);
    v_shares_outstanding NUMERIC(18,0);
    v_symbol VARCHAR(10);
BEGIN
    -- Get symbol for market data lookup
    SELECT symbol INTO v_symbol 
    FROM sec_10q_filings 
    WHERE filing_id = p_filing_id;
    
    -- Extract key financial metrics from details
    SELECT 
        MAX(CASE WHEN line_item ILIKE '%total revenue%' OR line_item ILIKE '%net sales%' 
            THEN current_period_amount END),
        MAX(CASE WHEN line_item ILIKE '%interest income%' 
            THEN current_period_amount ELSE 0 END),
        MAX(CASE WHEN line_item ILIKE '%interest expense%' 
            THEN current_period_amount ELSE 0 END),
        MAX(CASE WHEN line_item ILIKE '%total debt%' OR line_item ILIKE '%long-term debt%' 
            THEN current_period_amount ELSE 0 END),
        MAX(CASE WHEN line_item ILIKE '%cash and cash equivalents%' 
            THEN current_period_amount ELSE 0 END),
        MAX(CASE WHEN line_item ILIKE '%accounts receivable%' 
            THEN current_period_amount ELSE 0 END)
    INTO v_total_revenue, v_interest_income, v_interest_expense, 
         v_total_debt, v_cash_assets, v_receivables
    FROM sec_10q_financial_details
    WHERE filing_id = p_filing_id;
    
    -- Get current market price for market cap calculation
    SELECT price INTO v_current_price
    FROM stocks 
    WHERE symbol = v_symbol;
    
    -- Calculate or get shares outstanding
    SELECT current_period_amount INTO v_shares_outstanding
    FROM sec_10q_financial_details
    WHERE filing_id = p_filing_id 
        AND line_item ILIKE '%shares outstanding%'
    LIMIT 1;
    
    -- Calculate market cap
    IF v_current_price IS NOT NULL AND v_shares_outstanding IS NOT NULL THEN
        v_market_cap := v_current_price * v_shares_outstanding;
    END IF;
    
    -- Insert or update AAOIFI metrics
    INSERT INTO sec_10q_aaoifi_metrics (
        filing_id, total_revenue, interest_income_total, interest_expense_total,
        total_debt, cash_and_cash_equivalents, accounts_receivable_net,
        shares_outstanding, market_cap, market_price_used, market_price_date,
        interest_income_ratio, interest_expense_ratio, debt_to_market_cap_ratio,
        cash_to_market_cap_ratio, receivables_to_market_cap_ratio,
        passes_debt_test, passes_interest_income_test, passes_interest_expense_test,
        passes_cash_test, passes_receivables_test, overall_aaoifi_compliant,
        quantitative_score
    ) VALUES (
        p_filing_id, v_total_revenue, v_interest_income, v_interest_expense,
        v_total_debt, v_cash_assets, v_receivables,
        v_shares_outstanding, v_market_cap, v_current_price, CURRENT_DATE,
        -- Calculate ratios
        CASE WHEN v_total_revenue > 0 THEN (v_interest_income / v_total_revenue) * 100 ELSE 0 END,
        CASE WHEN v_total_revenue > 0 THEN (v_interest_expense / v_total_revenue) * 100 ELSE 0 END,
        CASE WHEN v_market_cap > 0 THEN (v_total_debt / v_market_cap) * 100 ELSE 0 END,
        CASE WHEN v_market_cap > 0 THEN (v_cash_assets / v_market_cap) * 100 ELSE 0 END,
        CASE WHEN v_market_cap > 0 THEN (v_receivables / v_market_cap) * 100 ELSE 0 END,
        -- AAOIFI compliance tests (using standard thresholds)
        CASE WHEN v_market_cap > 0 THEN (v_total_debt / v_market_cap) * 100 <= 30 ELSE FALSE END,
        CASE WHEN v_total_revenue > 0 THEN (v_interest_income / v_total_revenue) * 100 <= 5 ELSE TRUE END,
        CASE WHEN v_total_revenue > 0 THEN (v_interest_expense / v_total_revenue) * 100 <= 30 ELSE TRUE END,
        CASE WHEN v_market_cap > 0 THEN (v_cash_assets / v_market_cap) * 100 <= 30 ELSE FALSE END,
        CASE WHEN v_market_cap > 0 THEN (v_receivables / v_market_cap) * 100 <= 45 ELSE TRUE END,
        -- Overall compliance (all tests must pass)
        (CASE WHEN v_market_cap > 0 THEN (v_total_debt / v_market_cap) * 100 <= 30 ELSE FALSE END) AND
        (CASE WHEN v_total_revenue > 0 THEN (v_interest_income / v_total_revenue) * 100 <= 5 ELSE TRUE END) AND
        (CASE WHEN v_total_revenue > 0 THEN (v_interest_expense / v_total_revenue) * 100 <= 30 ELSE TRUE END) AND
        (CASE WHEN v_market_cap > 0 THEN (v_cash_assets / v_market_cap) * 100 <= 30 ELSE FALSE END) AND
        (CASE WHEN v_market_cap > 0 THEN (v_receivables / v_market_cap) * 100 <= 45 ELSE TRUE END),
        -- Quantitative score (percentage of tests passed)
        (
            (CASE WHEN v_market_cap > 0 AND (v_total_debt / v_market_cap) * 100 <= 30 THEN 20 ELSE 0 END) +
            (CASE WHEN v_total_revenue > 0 AND (v_interest_income / v_total_revenue) * 100 <= 5 THEN 20 ELSE 0 END) +
            (CASE WHEN v_total_revenue > 0 AND (v_interest_expense / v_total_revenue) * 100 <= 30 THEN 20 ELSE 0 END) +
            (CASE WHEN v_market_cap > 0 AND (v_cash_assets / v_market_cap) * 100 <= 30 THEN 20 ELSE 0 END) +
            (CASE WHEN v_market_cap > 0 AND (v_receivables / v_market_cap) * 100 <= 45 THEN 20 ELSE 0 END)
        )
    )
    ON CONFLICT (filing_id) DO UPDATE SET
        total_revenue = EXCLUDED.total_revenue,
        interest_income_total = EXCLUDED.interest_income_total,
        interest_expense_total = EXCLUDED.interest_expense_total,
        total_debt = EXCLUDED.total_debt,
        cash_and_cash_equivalents = EXCLUDED.cash_and_cash_equivalents,
        accounts_receivable_net = EXCLUDED.accounts_receivable_net,
        shares_outstanding = EXCLUDED.shares_outstanding,
        market_cap = EXCLUDED.market_cap,
        market_price_used = EXCLUDED.market_price_used,
        market_price_date = EXCLUDED.market_price_date,
        interest_income_ratio = EXCLUDED.interest_income_ratio,
        interest_expense_ratio = EXCLUDED.interest_expense_ratio,
        debt_to_market_cap_ratio = EXCLUDED.debt_to_market_cap_ratio,
        cash_to_market_cap_ratio = EXCLUDED.cash_to_market_cap_ratio,
        receivables_to_market_cap_ratio = EXCLUDED.receivables_to_market_cap_ratio,
        passes_debt_test = EXCLUDED.passes_debt_test,
        passes_interest_income_test = EXCLUDED.passes_interest_income_test,
        passes_interest_expense_test = EXCLUDED.passes_interest_expense_test,
        passes_cash_test = EXCLUDED.passes_cash_test,
        passes_receivables_test = EXCLUDED.passes_receivables_test,
        overall_aaoifi_compliant = EXCLUDED.overall_aaoifi_compliant,
        quantitative_score = EXCLUDED.quantitative_score,
        calculation_date = CURRENT_TIMESTAMP;
    
    RETURN TRUE;
    
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'Error calculating AAOIFI ratios for filing_id %: %', p_filing_id, SQLERRM;
    RETURN FALSE;
END;
$$ LANGUAGE plpgsql;

-- ==================================================================
-- 9. Create triggers for automatic updates
-- ==================================================================

CREATE OR REPLACE FUNCTION update_sec_10q_timestamp()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tr_sec_10q_filings_updated_at
    BEFORE UPDATE ON sec_10q_filings
    FOR EACH ROW
    EXECUTE FUNCTION update_sec_10q_timestamp();

-- ==================================================================
-- 10. Grant permissions
-- ==================================================================

GRANT SELECT, INSERT, UPDATE, DELETE ON sec_10q_filings TO PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON sec_10q_financial_details TO PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON sec_10q_business_segments TO PUBLIC;
GRANT SELECT, INSERT, UPDATE, DELETE ON sec_10q_aaoifi_metrics TO PUBLIC;

GRANT SELECT ON v_latest_10q_filings TO PUBLIC;
GRANT SELECT ON v_10q_income_statement TO PUBLIC;
GRANT SELECT ON v_10q_balance_sheet TO PUBLIC;
GRANT SELECT ON v_10q_business_segments TO PUBLIC;
GRANT SELECT ON v_10q_aaoifi_compliance TO PUBLIC;

GRANT EXECUTE ON FUNCTION calculate_10q_aaoifi_ratios TO PUBLIC;

-- ==================================================================
-- 11. Display table information and summary
-- ==================================================================

-- Show table structures
\d sec_10q_filings
\d sec_10q_financial_details
\d sec_10q_business_segments
\d sec_10q_aaoifi_metrics

-- Create summary view
CREATE VIEW v_sec_10q_tables_summary AS
SELECT 
    'sec_10q_filings' as table_name,
    'Master table for 10-Q filing metadata' as description,
    0 as record_count
UNION ALL
SELECT 
    'sec_10q_financial_details',
    'Detailed financial statement line items from 10-Q',
    0
UNION ALL
SELECT 
    'sec_10q_business_segments',
    'Business segment revenue and operating data',
    0
UNION ALL
SELECT 
    'sec_10q_aaoifi_metrics',
    'Calculated AAOIFI Islamic finance compliance metrics',
    0;

SELECT * FROM v_sec_10q_tables_summary;

-- ==================================================================
-- 12. Add table and column comments
-- ==================================================================

COMMENT ON TABLE sec_10q_filings IS 'Master table storing SEC 10-Q quarterly filing metadata and processing status for Islamic finance analysis';

COMMENT ON TABLE sec_10q_financial_details IS 'Detailed financial statement line items extracted from SEC 10-Q HTML filings, supporting comprehensive AAOIFI calculations';

COMMENT ON TABLE sec_10q_business_segments IS 'Business segment revenue and operating data from 10-Q filings, critical for mixed-business Islamic compliance screening';

COMMENT ON TABLE sec_10q_aaoifi_metrics IS 'Calculated AAOIFI Islamic finance compliance ratios and assessments based on detailed 10-Q financial data';

COMMENT ON VIEW v_latest_10q_filings IS 'Latest 10-Q filing data with key Islamic finance metrics for each company';

COMMENT ON VIEW v_10q_aaoifi_compliance IS 'Comprehensive AAOIFI Islamic finance compliance assessment based on SEC 10-Q primary source data';

SELECT 'SEC 10-Q comprehensive table structure created successfully!' as status;
SELECT 'Tables support: Full financial statements + Business segments + AAOIFI Islamic finance analysis' as features;  
SELECT 'Ready for 10-Q HTML extraction and processing pipeline!' as next_steps;
