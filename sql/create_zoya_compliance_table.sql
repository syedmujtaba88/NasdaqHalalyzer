-- Zoya Compliance Table Creation Script
-- This script creates the table for storing Zoya Finance compliance data

-- Create the zoya_compliance table
CREATE TABLE IF NOT EXISTS "NasdaqHalalyzer".zoya_compliance (
    compliance_id SERIAL PRIMARY KEY,
    symbol VARCHAR(20) NOT NULL UNIQUE,
    found_on_zoya BOOLEAN NOT NULL DEFAULT FALSE,
    compliance_status VARCHAR(100),
    compliance_url TEXT,
    scraped_date TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP,
    raw_html_snippet TEXT,
    error_message TEXT,
    
    -- Foreign key constraint to ensure referential integrity
    CONSTRAINT fk_zoya_compliance_symbol 
        FOREIGN KEY (symbol) 
        REFERENCES "NasdaqHalalyzer".stocks(symbol) 
        ON DELETE CASCADE 
        ON UPDATE CASCADE
);

-- Create indexes for better query performance
CREATE INDEX IF NOT EXISTS idx_zoya_compliance_symbol ON "NasdaqHalalyzer".zoya_compliance(symbol);
CREATE INDEX IF NOT EXISTS idx_zoya_compliance_scraped_date ON "NasdaqHalalyzer".zoya_compliance(scraped_date);
CREATE INDEX IF NOT EXISTS idx_zoya_compliance_found ON "NasdaqHalalyzer".zoya_compliance(found_on_zoya);
CREATE INDEX IF NOT EXISTS idx_zoya_compliance_status ON "NasdaqHalalyzer".zoya_compliance(compliance_status);

-- Add comments for documentation
COMMENT ON TABLE "NasdaqHalalyzer".zoya_compliance IS 'Stores Islamic compliance status data scraped from Zoya Finance';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.compliance_id IS 'Primary key, auto-incrementing';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.symbol IS 'Stock symbol (ticker)';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.found_on_zoya IS 'Whether the symbol was found on Zoya Finance website';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.compliance_status IS 'The compliance status text (e.g., "Compliant", "Non-Compliant")';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.compliance_url IS 'The URL that was scraped';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.scraped_date IS 'When the data was scraped';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.raw_html_snippet IS 'Raw HTML snippet of the compliance element';
COMMENT ON COLUMN "NasdaqHalalyzer".zoya_compliance.error_message IS 'Error message if scraping failed';
