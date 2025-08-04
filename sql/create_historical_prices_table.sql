-- Create NASDAQ Historical Prices Table
-- This table stores daily historical stock price data from the NASDAQ Historical API endpoint
-- Schema: NasdaqHalalyzer

SET search_path = "NasdaqHalalyzer", public;

-- Drop table if exists (for development purposes)
DROP TABLE IF EXISTS historical_prices CASCADE;

-- Create historical_prices table
CREATE TABLE historical_prices (
    -- Composite primary key (symbol + trade_date for uniqueness)
    symbol VARCHAR(20) NOT NULL,
    trade_date DATE NOT NULL,
    
    -- OHLC price data
    open_price DECIMAL(15,4),     -- Opening price
    high_price DECIMAL(15,4),     -- Highest price of the day
    low_price DECIMAL(15,4),      -- Lowest price of the day
    close_price DECIMAL(15,4),    -- Closing price
    
    -- Volume data
    volume BIGINT,                -- Number of shares traded
    
    -- Metadata
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Constraints
    PRIMARY KEY (symbol, trade_date),
    CONSTRAINT fk_historical_symbol FOREIGN KEY (symbol) REFERENCES stocks(symbol) ON DELETE CASCADE,
    
    -- Data validation constraints
    CONSTRAINT chk_positive_prices CHECK (
        (open_price IS NULL OR open_price > 0) AND
        (high_price IS NULL OR high_price > 0) AND
        (low_price IS NULL OR low_price > 0) AND
        (close_price IS NULL OR close_price > 0)
    ),
    CONSTRAINT chk_price_relationships CHECK (
        (high_price IS NULL OR low_price IS NULL OR high_price >= low_price) AND
        (high_price IS NULL OR open_price IS NULL OR high_price >= open_price) AND
        (high_price IS NULL OR close_price IS NULL OR high_price >= close_price) AND
        (low_price IS NULL OR open_price IS NULL OR low_price <= open_price) AND
        (low_price IS NULL OR close_price IS NULL OR low_price <= close_price)
    ),
    CONSTRAINT chk_non_negative_volume CHECK (volume IS NULL OR volume >= 0)
);

-- Create indexes for common queries
CREATE INDEX idx_historical_symbol ON historical_prices(symbol);
CREATE INDEX idx_historical_trade_date ON historical_prices(trade_date);
CREATE INDEX idx_historical_symbol_date_range ON historical_prices(symbol, trade_date);

-- Create indexes for price-based queries
CREATE INDEX idx_historical_close_price ON historical_prices(close_price) WHERE close_price IS NOT NULL;
CREATE INDEX idx_historical_volume ON historical_prices(volume) WHERE volume IS NOT NULL AND volume > 0;

-- Create partial indexes for recent data (last 2 years)
CREATE INDEX idx_historical_recent_data ON historical_prices(symbol, trade_date DESC) 
WHERE trade_date >= CURRENT_DATE - INTERVAL '2 years';

-- Create index for high volume trading days
CREATE INDEX idx_historical_high_volume ON historical_prices(symbol, volume DESC) 
WHERE volume IS NOT NULL AND volume > 1000000;

-- PostgreSQL parallel execution optimization settings
-- These can be set at session level for better performance on large datasets
/*
-- Enable parallel execution for large operations (uncomment as needed)
SET max_parallel_workers_per_gather = 4;        -- Use up to 4 parallel workers
SET parallel_tuple_cost = 0.1;                  -- Lower cost encourages parallelism
SET parallel_setup_cost = 1000.0;               -- Setup cost for parallel operations
SET min_parallel_table_scan_size = '8MB';       -- Minimum table size for parallel scan
SET min_parallel_index_scan_size = '512kB';     -- Minimum index size for parallel scan
SET force_parallel_mode = off;                  -- Don't force parallel for small queries

-- For analytical workloads, consider these additional settings:
SET work_mem = '256MB';                          -- Increase memory for sorts/aggregations
SET shared_buffers = '256MB';                    -- Already set in your optimization
SET effective_cache_size = '1GB';               -- Tell PostgreSQL about available cache
*/

-- Add comments for documentation
COMMENT ON TABLE historical_prices IS 'Daily historical stock price data from NASDAQ Historical API: https://api.nasdaq.com/api/quote/{SYMBOL}/historical?assetclass=stocks';
COMMENT ON COLUMN historical_prices.symbol IS 'Stock symbol (ticker), foreign key to stocks table';
COMMENT ON COLUMN historical_prices.trade_date IS 'Trading date for the price data';
COMMENT ON COLUMN historical_prices.open_price IS 'Opening price at market open in USD';
COMMENT ON COLUMN historical_prices.high_price IS 'Highest price during the trading day in USD';
COMMENT ON COLUMN historical_prices.low_price IS 'Lowest price during the trading day in USD';
COMMENT ON COLUMN historical_prices.close_price IS 'Closing price at market close in USD';
COMMENT ON COLUMN historical_prices.volume IS 'Total number of shares traded during the day';
COMMENT ON COLUMN historical_prices.created_at IS 'Record creation timestamp';
COMMENT ON COLUMN historical_prices.updated_at IS 'Record last update timestamp';

-- Create trigger for automatic updated_at timestamp
CREATE OR REPLACE FUNCTION update_historical_prices_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_historical_prices_updated_at 
    BEFORE UPDATE ON historical_prices 
    FOR EACH ROW 
    EXECUTE FUNCTION update_historical_prices_updated_at_column();

-- Create useful views for common analysis

-- View: Latest price for each stock
CREATE OR REPLACE VIEW latest_prices AS
SELECT DISTINCT ON (symbol)
    symbol,
    trade_date,
    open_price,
    high_price,
    low_price,
    close_price,
    volume
FROM historical_prices
ORDER BY symbol, trade_date DESC;

COMMENT ON VIEW latest_prices IS 'Latest available price data for each stock symbol';

-- View: Daily price changes and returns (highly optimized for parallel execution)
CREATE OR REPLACE VIEW daily_returns AS
SELECT 
    symbol,
    trade_date,
    close_price,
    LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date) as previous_close,
    close_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date) as price_change,
    CASE 
        WHEN LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date) > 0 
        THEN ROUND(((close_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date)) / 
                   LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date)) * 100, 4)
        ELSE NULL 
    END as return_percentage,
    volume
FROM historical_prices
WHERE close_price IS NOT NULL
ORDER BY symbol, trade_date;

COMMENT ON VIEW daily_returns IS 'Daily price changes and percentage returns for each stock (optimized for parallel execution - PostgreSQL will auto-parallelize for large result sets)';

-- Alternative: Parallel-friendly daily returns function for large datasets
CREATE OR REPLACE FUNCTION get_daily_returns_parallel(
    date_from DATE DEFAULT CURRENT_DATE - INTERVAL '1 year',
    date_to DATE DEFAULT CURRENT_DATE
) RETURNS TABLE(
    symbol VARCHAR(20),
    trade_date DATE,
    close_price DECIMAL(15,4),
    previous_close DECIMAL(15,4),
    price_change DECIMAL(15,4),
    return_percentage DECIMAL(8,4),
    volume BIGINT
) AS $$
BEGIN
    -- This function structure encourages PostgreSQL to use parallel execution
    RETURN QUERY
    SELECT 
        h.symbol,
        h.trade_date,
        h.close_price,
        LAG(h.close_price) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as previous_close,
        h.close_price - LAG(h.close_price) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_change,
        CASE 
            WHEN LAG(h.close_price) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) > 0 
            THEN ROUND(((h.close_price - LAG(h.close_price) OVER (PARTITION BY h.symbol ORDER BY h.trade_date)) / 
                       LAG(h.close_price) OVER (PARTITION BY h.symbol ORDER BY h.trade_date)) * 100, 4)
            ELSE NULL 
        END as return_percentage,
        h.volume
    FROM historical_prices h
    WHERE h.close_price IS NOT NULL
        AND h.trade_date BETWEEN date_from AND date_to
    ORDER BY h.symbol, h.trade_date;
END;
$$ LANGUAGE plpgsql PARALLEL SAFE;

COMMENT ON FUNCTION get_daily_returns_parallel IS 'Parallel-safe function for calculating daily returns over date ranges (marked PARALLEL SAFE for better performance)';

-- Optional: Materialized view for even better performance (optimized version)
-- This pre-computes the results and stores them physically for ultra-fast queries

CREATE MATERIALIZED VIEW daily_returns_materialized AS
SELECT 
    symbol,
    trade_date,
    close_price,
    LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date) as previous_close,
    close_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date) as price_change,
    CASE 
        WHEN LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date) > 0 
        THEN ROUND(((close_price - LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date)) / 
                   LAG(close_price) OVER (PARTITION BY symbol ORDER BY trade_date)) * 100, 4)
        ELSE NULL 
    END as return_percentage,
    volume
FROM historical_prices
WHERE close_price IS NOT NULL
ORDER BY symbol, trade_date;

-- Create optimized indexes on materialized view for lightning-fast queries
CREATE UNIQUE INDEX idx_daily_returns_mat_symbol_date ON daily_returns_materialized(symbol, trade_date);
CREATE INDEX idx_daily_returns_mat_return_pct ON daily_returns_materialized(return_percentage) WHERE return_percentage IS NOT NULL;
CREATE INDEX idx_daily_returns_mat_symbol_return ON daily_returns_materialized(symbol, return_percentage) WHERE return_percentage IS NOT NULL;
CREATE INDEX idx_daily_returns_mat_date_return ON daily_returns_materialized(trade_date, return_percentage) WHERE return_percentage IS NOT NULL;

-- Refresh the materialized view (run this after data updates)
-- REFRESH MATERIALIZED VIEW daily_returns_materialized;

-- For automatic refresh, you can create a function:
CREATE OR REPLACE FUNCTION refresh_daily_returns_materialized() 
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY daily_returns_materialized;
END;
$$ LANGUAGE plpgsql;

-- Usage examples for materialized view (much faster than regular view):
-- SELECT * FROM daily_returns_materialized WHERE symbol = 'AAPL' ORDER BY trade_date DESC LIMIT 10;
-- SELECT symbol, AVG(return_percentage) FROM daily_returns_materialized GROUP BY symbol ORDER BY AVG(return_percentage) DESC;
-- SELECT COUNT(*) FROM daily_returns_materialized WHERE return_percentage > 5;


-- View: Weekly price summary (high-performance aggregation)
CREATE OR REPLACE VIEW weekly_price_summary AS
SELECT 
    symbol,
    DATE_TRUNC('week', trade_date) as week_start,
    COUNT(*) as trading_days,
    MIN(low_price) as week_low,
    MAX(high_price) as week_high,
    -- Use array aggregation for first/last values - much faster than ROW_NUMBER
    (ARRAY_AGG(open_price ORDER BY trade_date ASC))[1] as week_open,
    (ARRAY_AGG(close_price ORDER BY trade_date DESC))[1] as week_close,
    ROUND(AVG(volume), 0) as avg_weekly_volume,
    SUM(volume) as total_weekly_volume
FROM historical_prices
WHERE trade_date >= CURRENT_DATE - INTERVAL '1 year'
    AND close_price IS NOT NULL
GROUP BY symbol, DATE_TRUNC('week', trade_date)
ORDER BY symbol, week_start DESC;

COMMENT ON VIEW weekly_price_summary IS 'Weekly aggregated price and volume data for the last year (optimized with ARRAY_AGG for better performance)';

-- View: Multi-period growth rates for investment analysis (highly optimized for performance)
CREATE OR REPLACE VIEW growth_rates AS
SELECT 
    ranked_prices.symbol,
    ranked_prices.current_date,
    ranked_prices.current_price,
    
    -- 1 Month Growth
    ranked_prices.price_1m_ago,
    ranked_prices.date_1m_ago,
    CASE 
        WHEN ranked_prices.price_1m_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_1m_ago) / ranked_prices.price_1m_ago) * 100, 4)
        ELSE NULL 
    END as growth_1m_pct,
    
    -- 3 Month Growth
    ranked_prices.price_3m_ago,
    ranked_prices.date_3m_ago,
    CASE 
        WHEN ranked_prices.price_3m_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_3m_ago) / ranked_prices.price_3m_ago) * 100, 4)
        ELSE NULL 
    END as growth_3m_pct,
    
    -- 6 Month Growth
    ranked_prices.price_6m_ago,
    ranked_prices.date_6m_ago,
    CASE 
        WHEN ranked_prices.price_6m_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_6m_ago) / ranked_prices.price_6m_ago) * 100, 4)
        ELSE NULL 
    END as growth_6m_pct,
    
    -- 1 Year Growth
    ranked_prices.price_1y_ago,
    ranked_prices.date_1y_ago,
    CASE 
        WHEN ranked_prices.price_1y_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_1y_ago) / ranked_prices.price_1y_ago) * 100, 4)
        ELSE NULL 
    END as growth_1y_pct,
    
    -- 3 Year Growth  
    ranked_prices.price_3y_ago,
    ranked_prices.date_3y_ago,
    CASE 
        WHEN ranked_prices.price_3y_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_3y_ago) / ranked_prices.price_3y_ago) * 100, 4)
        ELSE NULL 
    END as growth_3y_pct,
    
    -- 5 Year Growth
    ranked_prices.price_5y_ago,
    ranked_prices.date_5y_ago,
    CASE 
        WHEN ranked_prices.price_5y_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_5y_ago) / ranked_prices.price_5y_ago) * 100, 4)
        ELSE NULL 
    END as growth_5y_pct,
    
    -- Annualized Returns (CAGR - Compound Annual Growth Rate)
    CASE 
        WHEN ranked_prices.price_1y_ago > 0 
        THEN ROUND(((ranked_prices.current_price - ranked_prices.price_1y_ago) / ranked_prices.price_1y_ago) * 100, 4)
        ELSE NULL 
    END as cagr_1y,
    
    CASE 
        WHEN ranked_prices.price_3y_ago > 0 
        THEN ROUND((POWER((ranked_prices.current_price / ranked_prices.price_3y_ago), (1.0/3.0)) - 1) * 100, 4)
        ELSE NULL 
    END as cagr_3y,
    
    CASE 
        WHEN ranked_prices.price_5y_ago > 0 
        THEN ROUND((POWER((ranked_prices.current_price / ranked_prices.price_5y_ago), (1.0/5.0)) - 1) * 100, 4)
        ELSE NULL 
    END as cagr_5y,
    
    -- Investment Performance Metrics
    CASE 
        WHEN ranked_prices.price_1y_ago > 0 
        THEN ROUND((ranked_prices.current_price / ranked_prices.price_1y_ago), 4)
        ELSE NULL 
    END as multiplier_1y,
    
    CASE 
        WHEN ranked_prices.price_5y_ago > 0 
        THEN ROUND((ranked_prices.current_price / ranked_prices.price_5y_ago), 4)
        ELSE NULL 
    END as multiplier_5y,
    
    -- Growth Consistency Score (percentage of positive periods)
    (CASE WHEN ranked_prices.price_1m_ago IS NOT NULL AND ranked_prices.current_price > ranked_prices.price_1m_ago THEN 1 ELSE 0 END +
     CASE WHEN ranked_prices.price_3m_ago IS NOT NULL AND ranked_prices.current_price > ranked_prices.price_3m_ago THEN 1 ELSE 0 END +
     CASE WHEN ranked_prices.price_6m_ago IS NOT NULL AND ranked_prices.current_price > ranked_prices.price_6m_ago THEN 1 ELSE 0 END +
     CASE WHEN ranked_prices.price_1y_ago IS NOT NULL AND ranked_prices.current_price > ranked_prices.price_1y_ago THEN 1 ELSE 0 END +
     CASE WHEN ranked_prices.price_3y_ago IS NOT NULL AND ranked_prices.current_price > ranked_prices.price_3y_ago THEN 1 ELSE 0 END +
     CASE WHEN ranked_prices.price_5y_ago IS NOT NULL AND ranked_prices.current_price > ranked_prices.price_5y_ago THEN 1 ELSE 0 END
    ) * 100.0 / NULLIF(
        (CASE WHEN ranked_prices.price_1m_ago IS NOT NULL THEN 1 ELSE 0 END +
         CASE WHEN ranked_prices.price_3m_ago IS NOT NULL THEN 1 ELSE 0 END +
         CASE WHEN ranked_prices.price_6m_ago IS NOT NULL THEN 1 ELSE 0 END +
         CASE WHEN ranked_prices.price_1y_ago IS NOT NULL THEN 1 ELSE 0 END +
         CASE WHEN ranked_prices.price_3y_ago IS NOT NULL THEN 1 ELSE 0 END +
         CASE WHEN ranked_prices.price_5y_ago IS NOT NULL THEN 1 ELSE 0 END), 0
    ) as consistency_score

FROM (
    SELECT 
        h.symbol,
        h.close_price as current_price,
        h.trade_date as current_date,
        
        -- 1 Month ago
        LAG(h.close_price, 21) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_1m_ago,
        LAG(h.trade_date, 21) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as date_1m_ago,
        
        -- 3 Months ago  
        LAG(h.close_price, 63) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_3m_ago,
        LAG(h.trade_date, 63) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as date_3m_ago,
        
        -- 6 Months ago
        LAG(h.close_price, 126) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_6m_ago,
        LAG(h.trade_date, 126) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as date_6m_ago,
        
        -- 1 Year ago
        LAG(h.close_price, 252) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_1y_ago,
        LAG(h.trade_date, 252) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as date_1y_ago,
        
        -- 3 Years ago
        LAG(h.close_price, 756) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_3y_ago,
        LAG(h.trade_date, 756) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as date_3y_ago,
        
        -- 5 Years ago
        LAG(h.close_price, 1260) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as price_5y_ago,
        LAG(h.trade_date, 1260) OVER (PARTITION BY h.symbol ORDER BY h.trade_date) as date_5y_ago,
        
        -- Rank to get latest date for each symbol
        ROW_NUMBER() OVER (PARTITION BY h.symbol ORDER BY h.trade_date DESC) as rn
        
    FROM historical_prices h
    WHERE h.close_price IS NOT NULL
) ranked_prices
WHERE ranked_prices.rn = 1
ORDER BY ranked_prices.symbol;

COMMENT ON VIEW growth_rates IS 'Multi-period growth rates and investment performance metrics for strategic long-term investment analysis. Includes total returns, CAGR, multipliers, and consistency scores across 1M, 3M, 6M, 1Y, 3Y, and 5Y periods (highly optimized with CTE elimination and single-pass window functions for better performance)';

-- Function: Calculate moving average for a stock
CREATE OR REPLACE FUNCTION calculate_moving_average(
    stock_symbol VARCHAR(20),
    days INTEGER,
    end_date DATE DEFAULT CURRENT_DATE
) RETURNS TABLE(
    trade_date DATE,
    close_price DECIMAL(15,4),
    moving_avg DECIMAL(15,4)
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        h.trade_date,
        h.close_price,
        ROUND(
            AVG(h.close_price) OVER (
                ORDER BY h.trade_date 
                ROWS BETWEEN (days - 1) PRECEDING AND CURRENT ROW
            ), 4
        ) as moving_avg
    FROM historical_prices h
    WHERE h.symbol = stock_symbol
        AND h.close_price IS NOT NULL
        AND h.trade_date <= end_date
    ORDER BY h.trade_date DESC
    LIMIT 100;
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_moving_average IS 'Calculate moving average for a stock symbol over specified number of days';

-- Function: Get price volatility (standard deviation of returns)
CREATE OR REPLACE FUNCTION calculate_price_volatility(
    stock_symbol VARCHAR(20),
    days INTEGER DEFAULT 30
) RETURNS DECIMAL(8,4) AS $$
DECLARE
    volatility DECIMAL(8,4);
BEGIN
    SELECT 
        ROUND(STDDEV(return_percentage), 4)
    INTO volatility
    FROM (
        SELECT 
            ((close_price - LAG(close_price) OVER (ORDER BY trade_date)) / 
             LAG(close_price) OVER (ORDER BY trade_date)) * 100 as return_percentage
        FROM historical_prices
        WHERE symbol = stock_symbol
            AND close_price IS NOT NULL
            AND trade_date >= CURRENT_DATE - INTERVAL '1 day' * days
        ORDER BY trade_date DESC
    ) returns;
    
    RETURN COALESCE(volatility, 0);
END;
$$ LANGUAGE plpgsql;

COMMENT ON FUNCTION calculate_price_volatility IS 'Calculate price volatility (standard deviation of returns) for a stock';

-- PostgreSQL Parallel Execution Tips and Examples
-- Unlike Oracle's /*+ PARALLEL */ hints, PostgreSQL uses automatic parallel execution
-- based on table size, available workers, and query structure

-- Example queries that will benefit from parallel execution:
/*
-- 1. Enable parallel execution for the session (if not set globally)
SET max_parallel_workers_per_gather = 4;

-- 2. Large aggregation queries (PostgreSQL will auto-parallelize)
SELECT symbol, COUNT(*), AVG(close_price), STDDEV(close_price)
FROM historical_prices 
WHERE trade_date >= '2024-01-01'
GROUP BY symbol;

-- 3. Large table scans with filters
SELECT COUNT(*) 
FROM historical_prices 
WHERE close_price > 100 AND volume > 1000000;

-- 4. Use the parallel-safe function for large date ranges
SELECT * FROM get_daily_returns_parallel('2024-01-01', '2025-01-01');

-- 5. Check if a query is using parallel execution
EXPLAIN (ANALYZE, BUFFERS) 
SELECT symbol, AVG(close_price) 
FROM historical_prices 
GROUP BY symbol;
-- Look for "Parallel" nodes in the execution plan

-- 6. Force parallel execution for testing (use carefully)
SET force_parallel_mode = on;
SELECT COUNT(*) FROM daily_returns WHERE return_percentage > 5;
SET force_parallel_mode = off;

-- 7. Optimal settings for analytical workloads
SET work_mem = '256MB';                    -- More memory for sorts/aggregations
SET max_parallel_workers_per_gather = 4;  -- Use multiple CPU cores
SET parallel_tuple_cost = 0.1;            -- Encourage parallelism
*/

-- Create partition for future data (if needed for large datasets)
-- This is commented out but can be used for very large historical datasets
/*
-- Create partitioned table for better performance with large datasets
CREATE TABLE historical_prices_partitioned (
    LIKE historical_prices INCLUDING ALL
) PARTITION BY RANGE (trade_date);

-- Create partitions by year
CREATE TABLE historical_prices_2024 PARTITION OF historical_prices_partitioned
    FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');

CREATE TABLE historical_prices_2025 PARTITION OF historical_prices_partitioned
    FOR VALUES FROM ('2025-01-01') TO ('2026-01-01');
*/

-- Display table structure
\d historical_prices;

-- Show created views
\dv;

-- Show sample queries
\echo '';
\echo '=== SAMPLE QUERIES ===';
\echo '';
\echo '-- Count of historical records:';
\echo 'SELECT COUNT(*) as total_records FROM historical_prices;';
\echo '';
\echo '-- Latest prices view:';
\echo 'SELECT * FROM latest_prices LIMIT 5;';
\echo '';
\echo '-- Daily returns for a stock:';
\echo 'SELECT * FROM daily_returns WHERE symbol = ''NVDA'' ORDER BY trade_date DESC LIMIT 10;';
\echo '';
\echo '-- Use parallel daily returns function for large date ranges:';
\echo 'SELECT * FROM get_daily_returns_parallel(''2024-01-01'', ''2024-12-31'') WHERE symbol = ''AAPL'' ORDER BY trade_date DESC LIMIT 10;';
\echo '';
\echo '-- Get daily returns for all stocks in the last 3 months (parallel):';
\echo 'SELECT * FROM get_daily_returns_parallel((CURRENT_DATE - INTERVAL ''3 months'')::DATE, CURRENT_DATE) WHERE return_percentage > 5 ORDER BY return_percentage DESC LIMIT 20;';
\echo '';
\echo '-- Calculate 20-day moving average:';
\echo 'SELECT * FROM calculate_moving_average(''NVDA'', 20) LIMIT 10;';
\echo '';
\echo '-- Calculate 30-day volatility:';
\echo 'SELECT calculate_price_volatility(''NVDA'', 30) as volatility;';
\echo '';
\echo '=== PARALLEL FUNCTION USAGE EXAMPLES ===';
\echo '';
\echo '-- 1. Get daily returns for specific date range (uses parallel execution):';
\echo 'SELECT * FROM get_daily_returns_parallel(''2024-01-01'', ''2024-06-30'');';
\echo '';
\echo '-- 2. Get daily returns for last year (default behavior):';
\echo 'SELECT * FROM get_daily_returns_parallel();';
\echo '';
\echo '-- 3. Find biggest gainers in a specific period:';
\echo 'SELECT symbol, trade_date, return_percentage FROM get_daily_returns_parallel(''2024-01-01'', ''2024-12-31'') WHERE return_percentage > 10 ORDER BY return_percentage DESC;';
\echo '';
\echo '-- 4. Calculate average daily returns by symbol:';
\echo 'SELECT symbol, COUNT(*) as trading_days, ROUND(AVG(return_percentage), 4) as avg_daily_return FROM get_daily_returns_parallel(''2024-01-01'', ''2024-12-31'') GROUP BY symbol ORDER BY avg_daily_return DESC;';
\echo '';
\echo '-- 5. Check execution plan for parallel processing:';
\echo 'EXPLAIN (ANALYZE, BUFFERS) SELECT COUNT(*), AVG(return_percentage) FROM get_daily_returns_parallel(''2024-01-01'', ''2024-12-31'');';
\echo '';
