-- NASDAQ Halalyzer - Market Cap Category Enhancement
-- Adds market cap categorization based on NASDAQ criteria:
-- Mega (>$200B), Large ($10B-$200B), Medium ($2B-$10B), 
-- Small ($300M-$2B), Micro ($50M-$300M), Nano (<$50M)

-- Step 1: Add market_cap_category column to stocks table
ALTER TABLE "NasdaqHalalyzer".stocks 
ADD COLUMN IF NOT EXISTS market_cap_category VARCHAR(10);

-- Step 2: Create index for performance
CREATE INDEX IF NOT EXISTS idx_stocks_market_cap_category 
ON "NasdaqHalalyzer".stocks(market_cap_category);

-- Step 3: Create function to determine market cap category
CREATE OR REPLACE FUNCTION "NasdaqHalalyzer".get_market_cap_category(market_cap BIGINT)
RETURNS VARCHAR(10) AS $$
BEGIN
    -- Handle NULL or negative market cap
    IF market_cap IS NULL OR market_cap <= 0 THEN
        RETURN NULL;
    END IF;
    
    -- Categorize based on NASDAQ criteria (market cap in dollars)
    IF market_cap > 200000000000 THEN        -- > $200B
        RETURN 'Mega';
    ELSIF market_cap >= 10000000000 THEN     -- $10B - $200B
        RETURN 'Large';
    ELSIF market_cap >= 2000000000 THEN      -- $2B - $10B
        RETURN 'Medium';
    ELSIF market_cap >= 300000000 THEN       -- $300M - $2B
        RETURN 'Small';
    ELSIF market_cap >= 50000000 THEN        -- $50M - $300M
        RETURN 'Micro';
    ELSE                                     -- < $50M
        RETURN 'Nano';
    END IF;
END;
$$ LANGUAGE plpgsql IMMUTABLE;

-- Step 4: Create trigger function to automatically update market_cap_category
CREATE OR REPLACE FUNCTION "NasdaqHalalyzer".update_market_cap_category()
RETURNS TRIGGER AS $$
BEGIN
    -- Update market_cap_category based on market_cap value
    NEW.market_cap_category := "NasdaqHalalyzer".get_market_cap_category(NEW.market_cap);
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Step 5: Create trigger to fire on INSERT and UPDATE
DROP TRIGGER IF EXISTS trigger_update_market_cap_category ON "NasdaqHalalyzer".stocks;
CREATE TRIGGER trigger_update_market_cap_category
    BEFORE INSERT OR UPDATE OF market_cap
    ON "NasdaqHalalyzer".stocks
    FOR EACH ROW
    EXECUTE FUNCTION "NasdaqHalalyzer".update_market_cap_category();

-- Step 6: Populate existing records with market cap categories
UPDATE "NasdaqHalalyzer".stocks 
SET market_cap_category = "NasdaqHalalyzer".get_market_cap_category(market_cap)
WHERE market_cap_category IS NULL;

-- Step 7: Create index on market_cap for performance (if not exists)
CREATE INDEX IF NOT EXISTS idx_stocks_market_cap 
ON "NasdaqHalalyzer".stocks(market_cap);

-- Step 8: Add comment to document the categorization
COMMENT ON COLUMN "NasdaqHalalyzer".stocks.market_cap_category IS 
'NASDAQ market cap categorization: Mega (>$200B), Large ($10B-$200B), Medium ($2B-$10B), Small ($300M-$2B), Micro ($50M-$300M), Nano (<$50M)';

-- Step 9: Create view for market cap category statistics
CREATE OR REPLACE VIEW "NasdaqHalalyzer".market_cap_category_stats AS
SELECT 
    market_cap_category,
    COUNT(*) as stock_count,
    MIN(market_cap) as min_market_cap,
    MAX(market_cap) as max_market_cap,
    AVG(market_cap) as avg_market_cap,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) as percentage
FROM "NasdaqHalalyzer".stocks 
WHERE market_cap_category IS NOT NULL
GROUP BY market_cap_category
ORDER BY 
    CASE market_cap_category
        WHEN 'Mega' THEN 1
        WHEN 'Large' THEN 2
        WHEN 'Medium' THEN 3
        WHEN 'Small' THEN 4
        WHEN 'Micro' THEN 5
        WHEN 'Nano' THEN 6
        ELSE 7
    END;

-- Step 10: Grant necessary permissions
GRANT SELECT ON "NasdaqHalalyzer".market_cap_category_stats TO "NasdaqHalalyzer";
GRANT EXECUTE ON FUNCTION "NasdaqHalalyzer".get_market_cap_category(BIGINT) TO "NasdaqHalalyzer";

-- Verification queries
-- Check the distribution of market cap categories
-- SELECT * FROM "NasdaqHalalyzer".market_cap_category_stats;

-- Check some sample records
-- SELECT symbol, company_name, market_cap, market_cap_category 
-- FROM "NasdaqHalalyzer".stocks 
-- WHERE market_cap IS NOT NULL 
-- ORDER BY market_cap DESC 
-- LIMIT 20;

-- Test the function directly
-- SELECT 
--     250000000000 as market_cap,
--     "NasdaqHalalyzer".get_market_cap_category(250000000000) as category; -- Should return 'Mega'

COMMIT;
