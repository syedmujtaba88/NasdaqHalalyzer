-- Create NASDAQ Dividends Table
-- This table stores historical dividend data from the NASDAQ Dividends API endpoint
-- Schema: NasdaqHalalyzer

SET search_path = "NasdaqHalalyzer", public;

-- Drop table if exists (for development purposes)
DROP TABLE IF EXISTS dividends CASCADE;

-- Create dividends table
CREATE TABLE dividends (
    -- Composite primary key (symbol + ex_date for uniqueness)
    symbol VARCHAR(20) NOT NULL,
    ex_date DATE NOT NULL,
    
    -- Dividend details
    dividend_type VARCHAR(20) NOT NULL DEFAULT 'Cash',
    amount DECIMAL(10,4) NOT NULL,
    currency VARCHAR(3) NOT NULL DEFAULT 'USD',
    
    -- Important dates
    declaration_date DATE,
    record_date DATE,
    payment_date DATE,
    
    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    PRIMARY KEY (symbol, ex_date),
    CONSTRAINT fk_dividends_symbol FOREIGN KEY (symbol) REFERENCES stocks(symbol) ON DELETE CASCADE,
    CONSTRAINT chk_positive_amount CHECK (amount > 0),
    CONSTRAINT chk_valid_currency CHECK (currency ~ '^[A-Z]{3}$'),
    CONSTRAINT chk_date_order CHECK (
        declaration_date <= ex_date AND 
        ex_date <= record_date AND 
        record_date <= payment_date
    )
);

-- Create indexes for common queries
CREATE INDEX idx_dividends_symbol ON dividends(symbol);
CREATE INDEX idx_dividends_ex_date ON dividends(ex_date);
CREATE INDEX idx_dividends_payment_date ON dividends(payment_date) WHERE payment_date IS NOT NULL;
CREATE INDEX idx_dividends_amount ON dividends(amount) WHERE amount > 0;
CREATE INDEX idx_dividends_type ON dividends(dividend_type);
CREATE INDEX idx_dividends_currency ON dividends(currency);

-- Create a composite index for date range queries
CREATE INDEX idx_dividends_symbol_date_range ON dividends(symbol, ex_date);

-- Create index for recent dividends (last 2 years)
CREATE INDEX idx_dividends_recent ON dividends(symbol, ex_date) 
WHERE ex_date >= CURRENT_DATE - INTERVAL '2 years';

-- Add comments for documentation
COMMENT ON TABLE dividends IS 'Historical dividend data from NASDAQ Dividends API: https://api.nasdaq.com/api/quote/{SYMBOL}/dividends?assetclass=stocks';
COMMENT ON COLUMN dividends.symbol IS 'Stock symbol (ticker), foreign key to stocks table';
COMMENT ON COLUMN dividends.ex_date IS 'Ex-dividend date - date after which stock trades without dividend';
COMMENT ON COLUMN dividends.dividend_type IS 'Type of dividend (Cash, Stock, Special, etc.)';
COMMENT ON COLUMN dividends.amount IS 'Dividend amount per share in specified currency';
COMMENT ON COLUMN dividends.currency IS 'Currency code (ISO 3-letter code, e.g., USD)';
COMMENT ON COLUMN dividends.declaration_date IS 'Date when dividend was announced by company';
COMMENT ON COLUMN dividends.record_date IS 'Date to be on record to receive dividend';
COMMENT ON COLUMN dividends.payment_date IS 'Date when dividend is actually paid';
COMMENT ON COLUMN dividends.created_at IS 'Record creation timestamp';
COMMENT ON COLUMN dividends.updated_at IS 'Record last update timestamp';

-- Create trigger for automatic updated_at timestamp
CREATE OR REPLACE FUNCTION update_dividends_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_dividends_updated_at 
    BEFORE UPDATE ON dividends 
    FOR EACH ROW 
    EXECUTE FUNCTION update_dividends_updated_at_column();

-- Create useful views for common queries

-- View: Latest dividend information per stock
CREATE OR REPLACE VIEW latest_dividends AS
SELECT DISTINCT ON (symbol)
    symbol,
    ex_date,
    amount,
    dividend_type,
    payment_date,
    currency
FROM dividends
ORDER BY symbol, ex_date DESC;

COMMENT ON VIEW latest_dividends IS 'Latest dividend record for each stock symbol';

-- View: Annual dividend calculation (last 12 months)
CREATE OR REPLACE VIEW annual_dividends AS
SELECT 
    symbol,
    SUM(amount) as annual_dividend_amount,
    COUNT(*) as payment_count,
    MIN(ex_date) as first_dividend_date,
    MAX(ex_date) as last_dividend_date,
    ROUND(AVG(amount), 4) as average_dividend_amount
FROM dividends
WHERE ex_date >= CURRENT_DATE - INTERVAL '12 months'
GROUP BY symbol;

COMMENT ON VIEW annual_dividends IS 'Annual dividend summary for each stock (last 12 months)';

-- View: Quarterly dividend trends
CREATE OR REPLACE VIEW quarterly_dividend_trends AS
SELECT 
    symbol,
    EXTRACT(YEAR FROM ex_date) as year,
    EXTRACT(QUARTER FROM ex_date) as quarter,
    SUM(amount) as quarterly_amount,
    COUNT(*) as payment_count,
    AVG(amount) as average_amount
FROM dividends
WHERE ex_date >= CURRENT_DATE - INTERVAL '3 years'
GROUP BY symbol, EXTRACT(YEAR FROM ex_date), EXTRACT(QUARTER FROM ex_date)
ORDER BY symbol, year DESC, quarter DESC;

COMMENT ON VIEW quarterly_dividend_trends IS 'Quarterly dividend trends for dividend analysis';

-- Function: Calculate dividend yield based on current stock price
CREATE OR REPLACE FUNCTION calculate_dividend_yield(stock_symbol VARCHAR(20))
RETURNS DECIMAL(8,4) AS $$
DECLARE
    annual_div DECIMAL(10,4);
    current_price DECIMAL(15,4);
    yield_result DECIMAL(8,4);
BEGIN
    -- Get annual dividend (last 12 months)
    SELECT COALESCE(SUM(amount), 0) INTO annual_div
    FROM dividends
    WHERE symbol = stock_symbol 
        AND ex_date >= CURRENT_DATE - INTERVAL '12 months';
    
    -- Get current stock price
    SELECT price INTO current_price
    FROM stocks
    WHERE symbol = stock_symbol;
    
    -- Calculate yield
    IF current_price IS NULL OR current_price = 0 THEN
        RETURN NULL;
    END IF;
    
    yield_result := (annual_div / current_price) * 100;
    RETURN ROUND(yield_result, 4);
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_dividend_yield IS 'Calculate dividend yield percentage for a given stock symbol';

-- Display table structure
\d dividends;

-- Show created views
\dv;

-- Show sample queries
\echo '';
\echo '=== SAMPLE QUERIES ===';
\echo '';
\echo '-- Count of dividend records:';
\echo 'SELECT COUNT(*) as total_dividend_records FROM dividends;';
\echo '';
\echo '-- Latest dividends view:';
\echo 'SELECT * FROM latest_dividends LIMIT 5;';
\echo '';
\echo '-- Annual dividends summary:';
\echo 'SELECT * FROM annual_dividends LIMIT 5;';
\echo '';
\echo '-- Calculate dividend yield for a stock:';
\echo 'SELECT calculate_dividend_yield(''NVDA'') as nvda_yield;';
\echo '';
