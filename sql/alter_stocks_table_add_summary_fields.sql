-- Alter NASDAQ Stocks Table - Add Summary API Fields
-- This script adds columns for data from the Stock Summary API endpoint
-- Schema: NasdaqHalalyzer

SET search_path = "NasdaqHalalyzer", public;

-- Add new columns for enhanced stock data from Summary API
ALTER TABLE stocks 
ADD COLUMN IF NOT EXISTS exchange VARCHAR(20),
ADD COLUMN IF NOT EXISTS one_year_target DECIMAL(15,4),
ADD COLUMN IF NOT EXISTS share_volume BIGINT,
ADD COLUMN IF NOT EXISTS average_volume BIGINT,
ADD COLUMN IF NOT EXISTS previous_close DECIMAL(15,4),
ADD COLUMN IF NOT EXISTS fifty_two_week_high DECIMAL(15,4),
ADD COLUMN IF NOT EXISTS fifty_two_week_low DECIMAL(15,4),
ADD COLUMN IF NOT EXISTS annualized_dividend DECIMAL(10,4),
ADD COLUMN IF NOT EXISTS ex_dividend_date DATE,
ADD COLUMN IF NOT EXISTS dividend_payment_date DATE,
ADD COLUMN IF NOT EXISTS current_yield DECIMAL(8,4);

-- Create indexes for the new columns (performance optimization)
CREATE INDEX IF NOT EXISTS idx_stocks_exchange 
    ON stocks(exchange) 
    WHERE exchange IS NOT NULL AND exchange != '';

CREATE INDEX IF NOT EXISTS idx_stocks_one_year_target 
    ON stocks(one_year_target) 
    WHERE one_year_target IS NOT NULL AND one_year_target > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_share_volume 
    ON stocks(share_volume) 
    WHERE share_volume IS NOT NULL AND share_volume > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_average_volume 
    ON stocks(average_volume) 
    WHERE average_volume IS NOT NULL AND average_volume > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_previous_close 
    ON stocks(previous_close) 
    WHERE previous_close IS NOT NULL AND previous_close > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_52w_high 
    ON stocks(fifty_two_week_high) 
    WHERE fifty_two_week_high IS NOT NULL AND fifty_two_week_high > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_52w_low 
    ON stocks(fifty_two_week_low) 
    WHERE fifty_two_week_low IS NOT NULL AND fifty_two_week_low > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_dividend_yield 
    ON stocks(current_yield) 
    WHERE current_yield IS NOT NULL AND current_yield > 0;

CREATE INDEX IF NOT EXISTS idx_stocks_ex_dividend_date 
    ON stocks(ex_dividend_date) 
    WHERE ex_dividend_date IS NOT NULL;

-- Add comments for the new columns
COMMENT ON COLUMN stocks.exchange IS 'Trading exchange (e.g., NASDAQ-GS) from Summary API';
COMMENT ON COLUMN stocks.one_year_target IS '1-year price target in USD from Summary API';
COMMENT ON COLUMN stocks.share_volume IS 'Daily trading volume from Summary API';
COMMENT ON COLUMN stocks.average_volume IS 'Average trading volume from Summary API';
COMMENT ON COLUMN stocks.previous_close IS 'Previous day closing price in USD from Summary API';
COMMENT ON COLUMN stocks.fifty_two_week_high IS '52-week high price in USD from Summary API';
COMMENT ON COLUMN stocks.fifty_two_week_low IS '52-week low price in USD from Summary API';
COMMENT ON COLUMN stocks.annualized_dividend IS 'Annual dividend amount in USD from Summary API';
COMMENT ON COLUMN stocks.ex_dividend_date IS 'Ex-dividend date from Summary API';
COMMENT ON COLUMN stocks.dividend_payment_date IS 'Dividend payment date from Summary API';
COMMENT ON COLUMN stocks.current_yield IS 'Current dividend yield as decimal (e.g., 0.02 for 2%) from Summary API';

-- Update table comment to include both API endpoints
COMMENT ON TABLE stocks IS 'NASDAQ stock data from multiple API endpoints:
1. Stock Listing: https://api.nasdaq.com/api/screener/stocks
2. Stock Summary: https://api.nasdaq.com/api/quote/{SYMBOL}/summary?assetclass=stocks';

-- Display updated table structure
\d stocks;

-- Show summary of changes
SELECT 
    'New columns added:' as status,
    COUNT(*) as column_count
FROM information_schema.columns 
WHERE table_schema = 'NasdaqHalalyzer' 
    AND table_name = 'stocks' 
    AND column_name IN (
        'exchange', 'one_year_target', 'share_volume', 'average_volume',
        'previous_close', 'fifty_two_week_high', 'fifty_two_week_low',
        'annualized_dividend', 'ex_dividend_date', 'dividend_payment_date', 'current_yield'
    );

-- Show all indexes on the stocks table
SELECT 
    indexname,
    indexdef
FROM pg_indexes 
WHERE tablename = 'stocks' 
    AND schemaname = 'NasdaqHalalyzer'
ORDER BY indexname;
