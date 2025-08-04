"""
NASDAQ Dividend Data Fetcher

Fetches dividend data from NASDAQ API and stores in PostgreSQL database.
Handles current dividend metrics and historical dividend payment records
with high-performance batch processing.
"""

import re
from datetime import datetime, date
from typing import Optional, Dict, Any, List, Tuple
from decimal import Decimal, InvalidOperation
from dateutil import parser as date_parser

from .api import NasdaqAPI
from .database import DatabaseManager
from .config import config


class DividendDataProcessor:
    """Processes and stores NASDAQ dividend data with performance optimization."""
    
    # Dividend types we expect to see
    DIVIDEND_TYPES = ['Cash', 'Stock', 'Special', 'Spin-off', 'Split']
    
    def __init__(self):
        self.api = NasdaqAPI()
        self.db = DatabaseManager()
    
    def clean_dividend_amount(self, amount_str: Optional[str]) -> Tuple[Optional[Decimal], str]:
        """
        Clean and parse dividend amount strings.
        
        Args:
            amount_str: Raw amount string like '$0.01' or '$1.25' or '--'
            
        Returns:
            Tuple of (parsed_decimal_value, original_string)
        """
        if not amount_str or amount_str.strip() in ['', '--', 'N/A', 'n/a']:
            return None, amount_str or ''
        
        original = amount_str.strip()
        
        try:
            # Remove currency symbols and whitespace
            cleaned = re.sub(r'[\$,\s]', '', original)
            
            # Handle negative values (shouldn't happen with dividends, but just in case)
            if cleaned.startswith('-'):
                cleaned = cleaned[1:]
                is_negative = True
            else:
                is_negative = False
            
            # Convert to decimal
            if cleaned:
                value = Decimal(cleaned)
                if is_negative:
                    value = -value
                return value, amount_str
            else:
                return None, amount_str
                
        except (InvalidOperation, ValueError) as e:
            print(f"Warning: Could not parse dividend amount '{amount_str}': {e}")
            return None, amount_str
    
    def clean_percentage(self, pct_str: Optional[str]) -> Tuple[Optional[Decimal], str]:
        """
        Clean and parse percentage strings.
        
        Args:
            pct_str: Raw percentage string like '0.02%' or '1.25%'
            
        Returns:
            Tuple of (parsed_decimal_value, original_string)
        """
        if not pct_str or pct_str.strip() in ['', '--', 'N/A', 'n/a']:
            return None, pct_str or ''
        
        original = pct_str.strip()
        
        try:
            # Remove % symbol and convert to decimal representation
            cleaned = original.replace('%', '').replace(',', '').strip()
            
            if cleaned:
                # Store as the actual percentage value (0.02 for 0.02%)
                value = Decimal(cleaned)
                return value, pct_str
            else:
                return None, pct_str
                
        except (InvalidOperation, ValueError) as e:
            print(f"Warning: Could not parse percentage '{pct_str}': {e}")
            return None, pct_str
    
    def parse_dividend_date(self, date_str: Optional[str]) -> Optional[date]:
        """Parse dividend date from API response."""
        if not date_str or date_str.strip() in ['', '--', 'N/A']:
            return None
            
        try:
            # Handle formats like "06/11/2025" (MM/dd/yyyy)
            parsed_date = date_parser.parse(date_str.strip())
            return parsed_date.date()
        except Exception as e:
            print(f"Warning: Could not parse dividend date '{date_str}': {e}")
            return None
    
    def create_dividends_table(self) -> bool:
        """Create the dividends table if it doesn't exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS dividends (
            dividend_id BIGSERIAL PRIMARY KEY,
            symbol VARCHAR(20) NOT NULL,
            ex_date DATE NOT NULL,
            dividend_type VARCHAR(20) DEFAULT 'Cash',
            amount DECIMAL(10,4),
            amount_string VARCHAR(20),
            declaration_date DATE,
            record_date DATE,
            payment_date DATE,
            currency VARCHAR(3) DEFAULT 'USD',
            data_source VARCHAR(50) DEFAULT 'nasdaq_api',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            -- Unique constraint to prevent duplicates
            UNIQUE(symbol, ex_date, dividend_type, amount),
            
            -- Foreign key to stocks table
            FOREIGN KEY (symbol) REFERENCES stocks(symbol) ON DELETE CASCADE
        );
        
        -- Create indexes for performance
        CREATE INDEX IF NOT EXISTS idx_dividends_symbol ON dividends(symbol);
        CREATE INDEX IF NOT EXISTS idx_dividends_symbol_ex_date ON dividends(symbol, ex_date);
        CREATE INDEX IF NOT EXISTS idx_dividends_ex_date ON dividends(ex_date);
        CREATE INDEX IF NOT EXISTS idx_dividends_payment_date ON dividends(payment_date);
        CREATE INDEX IF NOT EXISTS idx_dividends_amount ON dividends(amount) WHERE amount IS NOT NULL;
        """
        
        try:
            self.db.execute_insert(create_table_sql)
            print("✓ Dividends table created/verified")
            return True
        except Exception as e:
            print(f"✗ Failed to create dividends table: {e}")
            return False
    
    def process_dividend_records(self, symbol: str, dividend_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Process dividend records from API response with date validation."""
        processed_records = []
        
        if not dividend_data:
            return processed_records
        
        # Get dividend rows
        rows = dividend_data.get('rows', [])
        if not rows:
            print(f"  Warning: No dividend rows found for {symbol}")
            return processed_records
        
        skipped_count = 0
        
        for row in rows:
            if not row or not isinstance(row, dict):
                continue
            
            # Parse all the dividend fields
            ex_date = self.parse_dividend_date(row.get('exOrEffDate'))
            if not ex_date:
                continue  # Skip records without ex-dividend date
            
            amount_value, amount_string = self.clean_dividend_amount(row.get('amount'))
            dividend_type = row.get('type', 'Cash').strip() if row.get('type') else 'Cash'
            declaration_date = self.parse_dividend_date(row.get('declarationDate'))
            record_date = self.parse_dividend_date(row.get('recordDate'))
            payment_date = self.parse_dividend_date(row.get('paymentDate'))
            currency = row.get('currency', 'USD').strip() if row.get('currency') else 'USD'
            
            # Validate date order: declaration_date ≤ ex_date ≤ payment_date
            # Skip records with invalid date sequences
            if self.validate_dividend_dates(declaration_date, ex_date, record_date, payment_date):
                record = {
                    'symbol': symbol.upper(),
                    'ex_date': ex_date,
                    'dividend_type': dividend_type,
                    'amount': amount_value,
                    'amount_string': amount_string,
                    'declaration_date': declaration_date,
                    'record_date': record_date,
                    'payment_date': payment_date,
                    'currency': currency
                }
                
                processed_records.append(record)
            else:
                skipped_count += 1
                print(f"  Warning: Skipped dividend record with invalid date sequence for {symbol} "
                      f"(ex_date: {ex_date}, declaration: {declaration_date}, payment: {payment_date})")
        
        if skipped_count > 0:
            print(f"  Skipped {skipped_count} records with invalid date sequences")
        
        return processed_records
    
    def validate_dividend_dates(self, declaration_date: Optional[date], ex_date: date, 
                               record_date: Optional[date], payment_date: Optional[date]) -> bool:
        """
        Validate that dividend dates are in logical order.
        
        Business rules:
        - ex_date is required
        - declaration_date should be before or equal to ex_date (if provided)
        - record_date should be close to ex_date (if provided)  
        - payment_date should be after ex_date (if provided)
        - No date should be more than 50 years in the past or future
        """
        try:
            # Ex-date is required
            if not ex_date:
                return False
            
            # Basic sanity check - dates shouldn't be wildly out of range
            from datetime import date as dt_date
            current_year = dt_date.today().year
            min_year = current_year - 50  # No dividends older than 50 years
            max_year = current_year + 10   # No dividends more than 10 years in future
            
            if ex_date.year < min_year or ex_date.year > max_year:
                return False
            
            # Declaration date validation
            if declaration_date:
                # Declaration should be before or equal to ex-date
                if declaration_date > ex_date:
                    return False
                # Declaration shouldn't be too far in the past (max 1 year before ex-date)
                if (ex_date - declaration_date).days > 365:
                    return False
                # Declaration date should also be in reasonable range
                if declaration_date.year < min_year or declaration_date.year > max_year:
                    return False
            
            # Record date validation (usually same as or close to ex-date)
            if record_date:
                # Record date should be close to ex-date (within 30 days)
                date_diff = abs((record_date - ex_date).days)
                if date_diff > 30:
                    return False
                # Record date should be in reasonable range
                if record_date.year < min_year or record_date.year > max_year:
                    return False
                # Record date should not be significantly before ex-date (more than 7 days)
                if record_date < ex_date and (ex_date - record_date).days > 7:
                    return False
            
            # Payment date validation
            if payment_date:
                # Payment should be after ex-date (allow some tolerance for old data)
                if payment_date < ex_date:
                    # For very old data (pre-2000), be more lenient
                    if ex_date.year >= 2000:
                        return False
                    # For pre-2000 data, still reject if wildly inconsistent
                    if (ex_date - payment_date).days > 365:  # More than 1 year difference
                        return False
                
                # Payment shouldn't be too far in the future (max 6 months after ex-date)
                if (payment_date - ex_date).days > 180:
                    return False
                    
                # Payment date should be in reasonable range
                if payment_date.year < min_year or payment_date.year > max_year:
                    return False
            
            return True
            
        except Exception as e:
            print(f"  Warning: Error validating dates: {e}")
            return False
    
    def insert_dividend_records(self, records: List[Dict[str, Any]]) -> int:
        """Insert dividend records into database using batch processing for better performance."""
        if not records:
            return 0
        
        # Prepare batch data
        batch_data = []
        for record in records:
            batch_data.append((
                record['symbol'],
                record['ex_date'],
                record['dividend_type'],
                record['amount'],
                record['amount_string'],
                record['declaration_date'],
                record['record_date'],
                record['payment_date'],
                record['currency'],
                'nasdaq_api'
            ))
        
        return self.batch_insert_dividend_records(batch_data)
    
    def batch_insert_dividend_records(self, batch_data: List[tuple]) -> int:
        """Perform high-performance batch insert of dividend records."""
        if not batch_data:
            return 0
        
        insert_sql = """
        INSERT INTO dividends (
            symbol, ex_date, dividend_type, amount, amount_string,
            declaration_date, record_date, payment_date, currency, data_source
        ) VALUES %s
        ON CONFLICT (symbol, ex_date, dividend_type, amount)
        DO UPDATE SET
            amount_string = EXCLUDED.amount_string,
            declaration_date = EXCLUDED.declaration_date,
            record_date = EXCLUDED.record_date,
            payment_date = EXCLUDED.payment_date,
            currency = EXCLUDED.currency,
            updated_at = CURRENT_TIMESTAMP
        """
        
        try:
            if not self.db.connection:
                raise Exception("No database connection")
            
            from psycopg2.extras import execute_values
            
            with self.db.connection.cursor() as cursor:
                # Use execute_values for high-performance batch insert
                execute_values(
                    cursor,
                    insert_sql,
                    batch_data,
                    template=None,
                    page_size=1000  # Process in chunks of 1000 records
                )
                self.db.connection.commit()
                return len(batch_data)
                
        except Exception as e:
            print(f"  Batch insert failed: {e}")
            if self.db.connection:
                self.db.connection.rollback()
            
            # Fallback to individual inserts if batch fails
            print("  Falling back to individual inserts...")
            return self.fallback_individual_inserts(batch_data)
    
    def fallback_individual_inserts(self, batch_data: List[tuple]) -> int:
        """Fallback method for individual inserts if batch insert fails."""
        insert_sql = """
        INSERT INTO dividends (
            symbol, ex_date, dividend_type, amount, amount_string,
            declaration_date, record_date, payment_date, currency, data_source
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
        ) ON CONFLICT (symbol, ex_date, dividend_type, amount)
        DO UPDATE SET
            amount_string = EXCLUDED.amount_string,
            declaration_date = EXCLUDED.declaration_date,
            record_date = EXCLUDED.record_date,
            payment_date = EXCLUDED.payment_date,
            currency = EXCLUDED.currency,
            updated_at = CURRENT_TIMESTAMP
        """
        
        successful = 0
        for params in batch_data:
            try:
                self.db.execute_insert(insert_sql, params)
                successful += 1
            except Exception:
                pass  # Skip failed records
        
        return successful
    
    def fetch_dividend_data(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Fetch dividend data for a symbol with fallback for special characters."""
        try:
            # First try the original symbol
            response = self.api.get_dividends(symbol)
            
            # If that fails and symbol contains forward slash, try alternative formats
            if not response and '/' in symbol:
                print(f"  Trying alternative formats for {symbol}...")
                
                # Try with dot notation (BRK/A -> BRK.A)
                alt_symbol = symbol.replace('/', '.')
                print(f"  Trying format: {alt_symbol}")
                response = self.api.get_dividends(alt_symbol)
                
                # If that doesn't work, try with dash
                if not response:
                    alt_symbol = symbol.replace('/', '-')
                    print(f"  Trying format: {alt_symbol}")
                    response = self.api.get_dividends(alt_symbol)
            
            return response
            
        except Exception as e:
            print(f"Error fetching dividend data for {symbol}: {e}")
            return None
    
    def process_symbol_dividends(self, symbol: str) -> Dict[str, int]:
        """Process dividend data for a single symbol with performance optimization."""
        import time
        start_time = time.time()
        
        print(f"Processing dividends for {symbol}...")
        
        # Fetch data from API with timing
        api_start = time.time()
        api_response = self.fetch_dividend_data(symbol)
        api_time = time.time() - api_start
        
        if not api_response:
            print(f"✗ No dividend data available for {symbol} (API time: {api_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 1}
        
        # Check if we have dividend data - it's nested under 'data'
        data = api_response.get('data', {})
        dividend_data = data.get('dividends')
        if not dividend_data:
            print(f"✗ No dividend history for {symbol} (API time: {api_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 0}  # Not an error, just no dividends
        
        # Process dividend records with timing
        process_start = time.time()
        dividend_records = self.process_dividend_records(symbol, dividend_data)
        process_time = time.time() - process_start
        
        # Insert records with timing
        if dividend_records:
            db_start = time.time()
            successful = self.insert_dividend_records(dividend_records)
            db_time = time.time() - db_start
            total_time = time.time() - start_time
            
            print(f"✓ Inserted {successful}/{len(dividend_records)} dividend records for {symbol}")
            print(f"  Performance: API={api_time:.2f}s, Processing={process_time:.2f}s, DB={db_time:.2f}s, Total={total_time:.2f}s")
            
            return {'processed': len(dividend_records), 'successful': successful, 'failed': len(dividend_records) - successful}
        else:
            total_time = time.time() - start_time
            print(f"✗ No dividend records processed for {symbol} (Total time: {total_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 0}
    
    def fetch_and_store_dividends(self, symbols: Optional[List[str]] = None, 
                                limit: int = 10,
                                fetch_all: bool = False,
                                force_update: bool = False) -> Dict[str, Any]:
        """
        Fetch and store dividend data for multiple symbols with performance optimization.
        
        Args:
            symbols: List of symbols to process, or None to auto-select
            limit: Maximum number of symbols to process if auto-selecting
            fetch_all: If True, process all symbols without limit
            force_update: If True, update symbols even if updated recently
        """
        import time
        start_time = time.time()
        
        print("NASDAQ Dividend Data Fetcher")
        print("=" * 50)
        
        # Connect to database
        if not self.db.connect():
            return {'processed': 0, 'successful': 0, 'failed': 0}
        
        try:
            # Create table if needed
            if not self.create_dividends_table():
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            # Adjust limit if fetch_all is True
            if fetch_all:
                limit = 10000  # High limit to get all symbols
                print("Fetching dividend data for ALL symbols...")
            
            # Get symbols to process
            if symbols is None:
                if force_update:
                    # Get all symbols (ignore update recency)
                    query = """
                    SELECT symbol 
                    FROM stocks 
                    ORDER BY symbol 
                    LIMIT %s
                    """
                    print("Force update mode: Processing all symbols regardless of recent updates")
                else:
                    # Get symbols that don't have dividend data
                    query = """
                    SELECT s.symbol 
                    FROM stocks s 
                    WHERE s.symbol NOT IN (
                        SELECT DISTINCT symbol FROM dividends WHERE symbol IS NOT NULL
                    )
                    ORDER BY s.symbol 
                    LIMIT %s
                    """
                    print("Smart update mode: Processing symbols without any dividend data")
                
                results = self.db.execute_query(query, (limit,))
                symbols = [row['symbol'] for row in results] if results else []
            
            if not symbols:
                print("✓ No symbols need dividend data processing")
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            print(f"✓ Processing {len(symbols)} symbols for dividend data")
            
            # Process each symbol with performance tracking
            total_processed = 0
            total_successful = 0
            total_failed = 0
            symbol_times = []
            successful_symbols = []
            failed_symbols = []
            
            for i, symbol in enumerate(symbols, 1):
                symbol_start = time.time()
                print(f"\n[{i}/{len(symbols)}] Processing {symbol}...")
                
                try:
                    results = self.process_symbol_dividends(symbol)
                    symbol_time = time.time() - symbol_start
                    symbol_times.append(symbol_time)
                    
                    total_processed += results['processed']
                    total_successful += results['successful']
                    total_failed += results['failed']
                    
                    if results['successful'] > 0:
                        successful_symbols.append(symbol)
                    elif results['failed'] > 0:
                        failed_symbols.append(symbol)
                    # If processed=0, successful=0, failed=0, it just means no dividends (normal)
                    
                except Exception as e:
                    symbol_time = time.time() - symbol_start
                    symbol_times.append(symbol_time)
                    print(f"✗ Error processing {symbol}: {e}")
                    failed_symbols.append(symbol)
                    total_failed += 1
                
                # Rate limiting with timing info
                if i < len(symbols):
                    print(f"  Symbol completed in {symbol_time:.2f}s. Rate limiting...")
                    time.sleep(0.1)
            
            # Performance Summary
            total_time = time.time() - start_time
            avg_time_per_symbol = sum(symbol_times) / len(symbol_times) if symbol_times else 0
            
            print(f"\n{'='*50}")
            print(f"DIVIDEND DATA PROCESSING COMPLETED")
            print(f"{'='*50}")
            print(f"Total symbols processed: {len(symbols)}")
            print(f"Symbols with dividends: {len(successful_symbols)}")
            print(f"Symbols with errors: {len(failed_symbols)}")
            print(f"Total Records Processed: {total_processed}")
            print(f"Successful: {total_successful}")
            print(f"Failed: {total_failed}")
            print(f"")
            print(f"PERFORMANCE METRICS:")
            print(f"Total execution time: {total_time:.2f}s")
            print(f"Average time per symbol: {avg_time_per_symbol:.2f}s")
            if total_successful > 0:
                records_per_second = total_successful / total_time
                print(f"Processing rate: {records_per_second:.1f} records/second")
            print(f"{'='*50}")
            
            return {
                'processed': total_processed,
                'successful': total_successful,
                'failed': total_failed,
                'successful_symbols': successful_symbols,
                'failed_symbols': failed_symbols
            }
            
        except Exception as e:
            print(f"✗ Error during dividend data processing: {e}")
            return {'processed': 0, 'successful': 0, 'failed': 0}
            
        finally:
            self.db.disconnect()
            self.api.close()
    
    def get_dividend_summary(self) -> Dict[str, Any]:
        """Get summary statistics of dividend data."""
        if not self.db.connect():
            return {}
            
        try:
            summary_sql = """
            SELECT 
                COUNT(DISTINCT symbol) as symbols_with_dividends,
                COUNT(*) as total_dividend_records,
                COUNT(DISTINCT ex_date) as unique_ex_dates,
                COUNT(DISTINCT dividend_type) as unique_dividend_types,
                MIN(ex_date) as earliest_dividend,
                MAX(ex_date) as latest_dividend,
                AVG(amount) as avg_dividend_amount,
                SUM(amount) as total_dividend_amount,
                COUNT(DISTINCT currency) as currencies_used
            FROM dividends
            WHERE amount IS NOT NULL
            """
            
            result = self.db.execute_query(summary_sql)
            return result[0] if result else {}
            
        except Exception as e:
            print(f"Error getting dividend summary: {e}")
            return {}
        finally:
            self.db.disconnect()


def main():
    """Main function to fetch dividend data."""
    print("NASDAQ Dividend Data Processing")
    print("=" * 50)
    
    processor = DividendDataProcessor()
    
    # Process dividend data for a small sample (limit to 5 symbols for testing)
    results = processor.fetch_and_store_dividends(limit=5)
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("DIVIDEND DATA SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = processor.get_dividend_summary()
        if summary:
            print(f"Symbols with dividends: {summary.get('symbols_with_dividends', 0)}")
            print(f"Total dividend records: {summary.get('total_dividend_records', 0)}")
            print(f"Unique ex-dividend dates: {summary.get('unique_ex_dates', 0)}")
            print(f"Dividend types: {summary.get('unique_dividend_types', 0)}")
            print(f"Date range: {summary.get('earliest_dividend', 'N/A')} to {summary.get('latest_dividend', 'N/A')}")
            if summary.get('avg_dividend_amount'):
                print(f"Average dividend amount: ${summary.get('avg_dividend_amount', 0):.4f}")
            if summary.get('total_dividend_amount'):
                print(f"Total dividend amount: ${summary.get('total_dividend_amount', 0):.2f}")
            print(f"Currencies used: {summary.get('currencies_used', 0)}")


if __name__ == "__main__":
    main()
