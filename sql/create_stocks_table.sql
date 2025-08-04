-- Create NASDAQ Stocks Table
-- This table stores stock data from the NASDAQ API endpoint
-- Schema: NasdaqHalalyzer

SET search_path = "NasdaqHalalyzer", public;

-- Drop table if exists (for development purposes)
DROP TABLE IF EXISTS stocks;

-- Create stocks table
CREATE TABLE stocks (
    -- Primary identifier
    symbol VARCHAR(20) PRIMARY KEY,
    
    -- Company information
    name TEXT NOT NULL,
    
    -- Financial data
    price DECIMAL(15, 4),  -- Price without $ symbol, supports high precision
    market_cap BIGINT,     -- Market capitalization as integer (stored in basic currency unit)
    
    -- Company details
    country VARCHAR(100),   -- Country of origin
    ipo_year INTEGER,      -- IPO year as integer, NULL for empty strings
    sector VARCHAR(100),   -- Business sector
    industry TEXT,         -- Industry description (can be long)
    
    -- Reference data
    url VARCHAR(500),      -- NASDAQ URL path
    
    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Create indexes for common queries
CREATE INDEX idx_stocks_sector ON stocks(sector) WHERE sector IS NOT NULL AND sector != '';
CREATE INDEX idx_stocks_industry ON stocks(industry) WHERE industry IS NOT NULL AND industry != '';
CREATE INDEX idx_stocks_country ON stocks(country) WHERE country IS NOT NULL AND country != '';
CREATE INDEX idx_stocks_ipo_year ON stocks(ipo_year) WHERE ipo_year IS NOT NULL;
CREATE INDEX idx_stocks_market_cap ON stocks(market_cap) WHERE market_cap IS NOT NULL AND market_cap > 0;
CREATE INDEX idx_stocks_price ON stocks(price) WHERE price IS NOT NULL AND price > 0;

-- Add comments for documentation
COMMENT ON TABLE stocks IS 'NASDAQ stock data from multiple API endpoints:
1. Stock Listing: https://api.nasdaq.com/api/screener/stocks
2. Stock Summary: https://api.nasdaq.com/api/quote/{SYMBOL}/summary?assetclass=stocks';
COMMENT ON COLUMN stocks.symbol IS 'Stock symbol (ticker), primary identifier';
COMMENT ON COLUMN stocks.name IS 'Full company name';
COMMENT ON COLUMN stocks.price IS 'Last sale price in USD (lastsale field from API)';
COMMENT ON COLUMN stocks.market_cap IS 'Market capitalization in USD';
COMMENT ON COLUMN stocks.country IS 'Country where company is based';
COMMENT ON COLUMN stocks.ipo_year IS 'Year of Initial Public Offering';
COMMENT ON COLUMN stocks.sector IS 'Business sector classification';
COMMENT ON COLUMN stocks.industry IS 'Detailed industry description';
COMMENT ON COLUMN stocks.url IS 'NASDAQ website URL path for the stock';
COMMENT ON COLUMN stocks.created_at IS 'Record creation timestamp';
COMMENT ON COLUMN stocks.updated_at IS 'Record last update timestamp';

-- Create trigger for automatic updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_stocks_updated_at 
    BEFORE UPDATE ON stocks 
    FOR EACH ROW 
    EXECUTE FUNCTION update_updated_at_column();

-- Display table structure
\d stocks;
