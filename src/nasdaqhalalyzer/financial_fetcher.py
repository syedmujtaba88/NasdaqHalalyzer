"""
NASDAQ Financial Data Fetcher

Fetches financial data from NASDAQ API and stores in PostgreSQL database.
Handles Income Statement, Balance Sheet, Cash Flow, and Financial Ratios data
for both annual and quarterly reporting periods.
"""

import re
from datetime import datetime, date
from typing import Optional, Dict, Any, List, Tuple
from decimal import Decimal, InvalidOperation
from dateutil import parser as date_parser

from .api import NasdaqAPI
from .database import DatabaseManager
from .config import config


class FinancialDataProcessor:
    """Processes and stores NASDAQ financial data."""
    
    # Mapping of API table names to our standardized report types
    REPORT_TYPE_MAPPING = {
        'incomeStatementTable': 'income_statement',
        'balanceSheetTable': 'balance_sheet',
        'cashFlowTable': 'cash_flow',
        'financialRatiosTable': 'financial_ratios'
    }
    
    # Frequency mapping
    FREQUENCY_MAPPING = {
        1: 'annual',
        2: 'quarterly'
    }
    
    def __init__(self):
        self.api = NasdaqAPI()
        self.db = DatabaseManager()
    
    def clean_financial_amount(self, amount_str: Optional[str]) -> Tuple[Optional[Decimal], str]:
        """
        Clean and parse financial amount strings.
        
        Args:
            amount_str: Raw amount string like '$130,497,000' or '45.2%' or '--' or '∞'
            
        Returns:
            Tuple of (parsed_decimal_value, original_string)
        """
        if not amount_str or amount_str.strip() in ['', '--', 'N/A', 'n/a']:
            return None, amount_str or ''
        
        original = amount_str.strip()
        
        # Handle infinity values
        if original in ['∞', 'inf', 'infinity']:
            return None, original  # Store as NULL but keep original string
        if original in ['-∞', '-inf', '-infinity']:
            return None, original  # Store as NULL but keep original string
        
        try:
            # Handle percentage values
            if '%' in original:
                cleaned = original.replace('%', '').replace(',', '').strip()
                # Convert percentage to decimal (e.g., "45.2%" -> 0.452)
                return Decimal(cleaned) / 100, original
            
            # Handle negative values in parentheses
            is_negative = False
            if original.startswith('(') and original.endswith(')'):
                is_negative = True
                original = original[1:-1]  # Remove parentheses
            
            # Remove currency symbols, commas, and whitespace
            cleaned = re.sub(r'[\$,\s]', '', original)
            
            # Handle negative sign
            if cleaned.startswith('-'):
                is_negative = True
                cleaned = cleaned[1:]
            
            # Convert to decimal
            if cleaned:
                value = Decimal(cleaned)
                if is_negative:
                    value = -value
                return value, amount_str
            else:
                return None, amount_str
                
        except (InvalidOperation, ValueError) as e:
            print(f"Warning: Could not parse financial amount '{amount_str}': {e}")
            return None, amount_str
    
    def parse_period_date(self, date_str: Optional[str]) -> Optional[date]:
        """Parse period ending date from header."""
        if not date_str or date_str.strip() in ['', '--', 'N/A']:
            return None
            
        try:
            # Handle formats like "1/26/2025" or "Jan 26, 2025"
            parsed_date = date_parser.parse(date_str.strip())
            return parsed_date.date()
        except Exception as e:
            print(f"Warning: Could not parse period date '{date_str}': {e}")
            return None
    
    def create_financials_table(self) -> bool:
        """Create the financials table if it doesn't exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS financials (
            financial_id BIGSERIAL PRIMARY KEY,
            symbol VARCHAR(10) NOT NULL,
            report_type VARCHAR(20) NOT NULL CHECK (report_type IN ('income_statement', 'balance_sheet', 'cash_flow', 'financial_ratios')),
            frequency_type VARCHAR(10) NOT NULL CHECK (frequency_type IN ('annual', 'quarterly')),
            period_ending DATE NOT NULL,
            line_item VARCHAR(100) NOT NULL,
            amount NUMERIC(18,2),
            amount_string VARCHAR(50),
            display_order INTEGER,
            data_source VARCHAR(50) DEFAULT 'nasdaq_api',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            
            -- Unique constraint to prevent duplicates
            UNIQUE(symbol, report_type, frequency_type, period_ending, line_item),
            
            -- Foreign key to stocks table
            FOREIGN KEY (symbol) REFERENCES stocks(symbol) ON DELETE CASCADE
        );
        
        -- Create indexes for performance
        CREATE INDEX IF NOT EXISTS idx_financials_symbol_report ON financials(symbol, report_type, frequency_type);
        CREATE INDEX IF NOT EXISTS idx_financials_symbol_period ON financials(symbol, period_ending);
        CREATE INDEX IF NOT EXISTS idx_financials_line_item ON financials(line_item, report_type);
        """
        
        try:
            self.db.execute_insert(create_table_sql)
            print("✓ Financials table created/verified")
            return True
        except Exception as e:
            print(f"✗ Failed to create financials table: {e}")
            return False
    
    def extract_periods_from_headers(self, headers: Dict[str, str]) -> List[Tuple[str, Optional[date]]]:
        """Extract period information from table headers."""
        periods = []
        
        if not headers:
            return periods
        
        # Headers are typically: value1="Period Ending:", value2="1/26/2025", value3="1/28/2024", etc.
        for key, value in headers.items():
            if key.startswith('value') and key != 'value1':  # Skip the label column
                period_date = self.parse_period_date(value)
                if period_date:
                    periods.append((key, period_date))
        
        return periods
    
    def process_financial_table(self, symbol: str, table_name: str, table_data: Dict[str, Any], 
                               frequency_type: str) -> List[Dict[str, Any]]:
        """Process a single financial table (income statement, balance sheet, etc.)."""
        
        if table_name not in self.REPORT_TYPE_MAPPING:
            print(f"Warning: Unknown table type '{table_name}', skipping")
            return []
        
        if not table_data:
            print(f"Warning: No data for table '{table_name}', skipping")
            return []
        
        if not isinstance(table_data, dict):
            print(f"Warning: Invalid data type for table '{table_name}': {type(table_data)}, skipping")
            return []
        
        report_type = self.REPORT_TYPE_MAPPING[table_name]
        
        # Extract headers and periods
        headers = table_data.get('headers')
        if not headers:
            print(f"Warning: No headers found in {table_name}")
            return []
        
        periods = self.extract_periods_from_headers(headers)
        
        if not periods:
            print(f"Warning: No valid periods found in {table_name} headers")
            return []
        
        # Process each row of financial data
        rows = table_data.get('rows')
        if not rows:
            print(f"Warning: No rows found in {table_name}")
            return []
            
        processed_records = []
        
        for row_index, row in enumerate(rows):
            if not row or not isinstance(row, dict):
                continue
                
            line_item = row.get('value1')
            if not line_item:
                continue
                
            line_item = line_item.strip()
            
            # Skip empty or header-style rows
            if not line_item or line_item.endswith(':'):
                continue
            
            # Process each period's value for this line item
            for period_key, period_date in periods:
                amount_str = row.get(period_key, '')
                amount_value, original_str = self.clean_financial_amount(amount_str)
                
                record = {
                    'symbol': symbol.upper(),
                    'report_type': report_type,
                    'frequency_type': frequency_type,
                    'period_ending': period_date,
                    'line_item': line_item,
                    'amount': amount_value,
                    'amount_string': original_str,
                    'display_order': row_index
                }
                
                processed_records.append(record)
        
        return processed_records
    
    def insert_financial_records(self, records: List[Dict[str, Any]]) -> int:
        """Insert financial records into database using batch processing for better performance."""
        if not records:
            return 0
        
        # Prepare batch data
        batch_data = []
        for record in records:
            batch_data.append((
                record['symbol'],
                record['report_type'],
                record['frequency_type'],
                record['period_ending'],
                record['line_item'],
                record['amount'],
                record['amount_string'],
                record['display_order'],
                'nasdaq_api'
            ))
        
        return self.batch_insert_financial_records(batch_data)
    
    def batch_insert_financial_records(self, batch_data: List[tuple]) -> int:
        """Perform high-performance batch insert of financial records."""
        if not batch_data:
            return 0
        
        insert_sql = """
        INSERT INTO financials (
            symbol, report_type, frequency_type, period_ending, line_item,
            amount, amount_string, display_order, data_source
        ) VALUES %s
        ON CONFLICT (symbol, report_type, frequency_type, period_ending, line_item)
        DO UPDATE SET
            amount = EXCLUDED.amount,
            amount_string = EXCLUDED.amount_string,
            display_order = EXCLUDED.display_order,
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
        INSERT INTO financials (
            symbol, report_type, frequency_type, period_ending, line_item,
            amount, amount_string, display_order, data_source
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s
        ) ON CONFLICT (symbol, report_type, frequency_type, period_ending, line_item)
        DO UPDATE SET
            amount = EXCLUDED.amount,
            amount_string = EXCLUDED.amount_string,
            display_order = EXCLUDED.display_order,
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
    
    def fetch_financial_data(self, symbol: str, frequency: int = 1) -> Optional[Dict[str, Any]]:
        """Fetch financial data for a symbol with fallback for special characters."""
        try:
            # First try the original symbol
            response = self.api.get_financials(symbol, frequency)
            
            # If that fails and symbol contains forward slash, try alternative formats
            if not response and '/' in symbol:
                print(f"  Trying alternative formats for {symbol}...")
                
                # Try with dot notation (BRK/A -> BRK.A)
                alt_symbol = symbol.replace('/', '.')
                print(f"  Trying format: {alt_symbol}")
                response = self.api.get_financials(alt_symbol, frequency)
                
                # If that doesn't work, try with dash
                if not response:
                    alt_symbol = symbol.replace('/', '-')
                    print(f"  Trying format: {alt_symbol}")
                    response = self.api.get_financials(alt_symbol, frequency)
            
            return response
            
        except Exception as e:
            print(f"Error fetching financial data for {symbol}: {e}")
            return None
    
    def process_symbol_financials(self, symbol: str, frequency: int = 1) -> Dict[str, int]:
        """Process financial data for a single symbol with performance optimization."""
        import time
        start_time = time.time()
        
        frequency_type = self.FREQUENCY_MAPPING.get(frequency, 'annual')
        
        print(f"Processing {frequency_type} financials for {symbol}...")
        
        # Fetch data from API with timing
        api_start = time.time()
        api_response = self.fetch_financial_data(symbol, frequency)
        api_time = time.time() - api_start
        
        if not api_response or 'data' not in api_response:
            print(f"✗ No financial data available for {symbol} (API time: {api_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 1}
        
        data = api_response['data']
        if not data:
            print(f"✗ Empty data response for {symbol} (API time: {api_time:.2f}s)")
            print(f"  API response keys: {list(api_response.keys()) if api_response else 'None'}")
            return {'processed': 0, 'successful': 0, 'failed': 1}
        
        # Process financial tables with timing
        process_start = time.time()
        all_records = []
        
        # Process each financial table
        for table_name in self.REPORT_TYPE_MAPPING.keys():
            if table_name in data and data[table_name] is not None:
                try:
                    table_records = self.process_financial_table(
                        symbol, table_name, data[table_name], frequency_type
                    )
                    all_records.extend(table_records)
                    print(f"  Processed {len(table_records)} records from {table_name}")
                except Exception as e:
                    print(f"  ✗ Error processing {table_name} for {symbol}: {e}")
                    continue
            else:
                if table_name in data:
                    print(f"  Warning: {table_name} is None for {symbol}")
                else:
                    print(f"  Warning: No {table_name} data for {symbol}")
        
        process_time = time.time() - process_start
        
        # Insert all records with timing
        if all_records:
            db_start = time.time()
            successful = self.insert_financial_records(all_records)
            db_time = time.time() - db_start
            total_time = time.time() - start_time
            
            print(f"✓ Inserted {successful}/{len(all_records)} financial records for {symbol}")
            print(f"  Performance: API={api_time:.2f}s, Processing={process_time:.2f}s, DB={db_time:.2f}s, Total={total_time:.2f}s")
            
            return {'processed': len(all_records), 'successful': successful, 'failed': len(all_records) - successful}
        else:
            total_time = time.time() - start_time
            print(f"✗ No financial records processed for {symbol} (Total time: {total_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 1}
    
    def fetch_and_store_financials(self, symbols: Optional[List[str]] = None, 
                                 frequencies: List[int] = [1, 2], 
                                 limit: int = 10,
                                 fetch_all: bool = False,
                                 force_update: bool = False) -> Dict[str, Any]:
        """
        Fetch and store financial data for multiple symbols with performance optimization.
        
        Args:
            symbols: List of symbols to process, or None to auto-select
            frequencies: List of frequencies (1=annual, 2=quarterly)
            limit: Maximum number of symbols to process if auto-selecting
            fetch_all: If True, process all symbols without limit
            force_update: If True, update symbols even if updated within 3 months
        """
        import time
        start_time = time.time()
        
        print("NASDAQ Financial Data Fetcher")
        print("=" * 50)
        
        # Connect to database
        if not self.db.connect():
            return {'processed': 0, 'successful': 0, 'failed': 0}
        
        try:
            # Create table if needed
            if not self.create_financials_table():
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            # Adjust limit if fetch_all is True
            if fetch_all:
                limit = 10000  # High limit to get all symbols
                print("Fetching financial data for ALL symbols...")
            
            # Get symbols to process
            if symbols is None:
                if force_update:
                    # Get all symbols (ignore update recency) - simplified query
                    query = """
                    SELECT symbol 
                    FROM stocks 
                    ORDER BY symbol 
                    LIMIT %s
                    """
                    print("Force update mode: Processing all symbols regardless of recent updates")
                else:
                    # Get symbols that don't have financial data - simplified query
                    query = """
                    SELECT s.symbol 
                    FROM stocks s 
                    WHERE s.symbol NOT IN (
                        SELECT DISTINCT symbol FROM financials WHERE symbol IS NOT NULL
                    )
                    ORDER BY s.symbol 
                    LIMIT %s
                    """
                    print("Smart update mode: Processing symbols without any financial data")
                
                results = self.db.execute_query(query, (limit,))
                symbols = [row['symbol'] for row in results] if results else []
            
            if not symbols:
                print("✓ No symbols need financial data processing")
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            print(f"✓ Processing {len(symbols)} symbols for financial data")
            
            # Process each symbol and frequency combination with performance tracking
            total_processed = 0
            total_successful = 0
            total_failed = 0
            symbol_times = []
            
            total_combinations = len(symbols) * len(frequencies)
            current_combination = 0
            
            for symbol in symbols:
                for frequency in frequencies:
                    current_combination += 1
                    frequency_type = self.FREQUENCY_MAPPING.get(frequency, 'annual')
                    
                    symbol_start = time.time()
                    print(f"\n[{current_combination}/{total_combinations}] Processing {symbol} ({frequency_type})...")
                    
                    try:
                        results = self.process_symbol_financials(symbol, frequency)
                        symbol_time = time.time() - symbol_start
                        symbol_times.append(symbol_time)
                        
                        total_processed += results['processed']
                        total_successful += results['successful']
                        total_failed += results['failed']
                        
                    except Exception as e:
                        symbol_time = time.time() - symbol_start
                        symbol_times.append(symbol_time)
                        print(f"✗ Error processing {symbol} (freq {frequency}): {e}")
                        total_failed += 1
                    
                    # Rate limiting with timing info
                    if current_combination < total_combinations:
                        print(f"  Combination completed in {symbol_time:.2f}s. Rate limiting...")
                        time.sleep(0.1)
            
            # Performance Summary
            total_time = time.time() - start_time
            avg_time_per_combination = sum(symbol_times) / len(symbol_times) if symbol_times else 0
            
            print(f"\n{'='*50}")
            print(f"FINANCIAL DATA PROCESSING COMPLETED")
            print(f"{'='*50}")
            print(f"Total symbol-frequency combinations: {total_combinations}")
            print(f"Total Records Processed: {total_processed}")
            print(f"Successful: {total_successful}")
            print(f"Failed: {total_failed}")
            print(f"")
            print(f"PERFORMANCE METRICS:")
            print(f"Total execution time: {total_time:.2f}s")
            print(f"Average time per combination: {avg_time_per_combination:.2f}s")
            if total_successful > 0:
                records_per_second = total_successful / total_time
                print(f"Processing rate: {records_per_second:.1f} records/second")
            print(f"{'='*50}")
            
            return {
                'processed': total_processed,
                'successful': total_successful,
                'failed': total_failed
            }
            
        except Exception as e:
            print(f"✗ Error during financial data processing: {e}")
            return {'processed': 0, 'successful': 0, 'failed': 0}
            
        finally:
            self.db.disconnect()
            self.api.close()
    
    def get_financial_summary(self) -> Dict[str, Any]:
        """Get summary statistics of financial data."""
        if not self.db.connect():
            return {}
            
        try:
            summary_sql = """
            SELECT 
                COUNT(DISTINCT symbol) as symbols_with_financials,
                COUNT(DISTINCT CASE WHEN report_type = 'income_statement' THEN symbol END) as symbols_with_income,
                COUNT(DISTINCT CASE WHEN report_type = 'balance_sheet' THEN symbol END) as symbols_with_balance,
                COUNT(DISTINCT CASE WHEN report_type = 'cash_flow' THEN symbol END) as symbols_with_cashflow,
                COUNT(DISTINCT CASE WHEN report_type = 'financial_ratios' THEN symbol END) as symbols_with_ratios,
                COUNT(DISTINCT CASE WHEN frequency_type = 'annual' THEN symbol END) as symbols_with_annual,
                COUNT(DISTINCT CASE WHEN frequency_type = 'quarterly' THEN symbol END) as symbols_with_quarterly,
                COUNT(*) as total_financial_records,
                COUNT(DISTINCT period_ending) as unique_periods,
                COUNT(DISTINCT line_item) as unique_line_items
            FROM financials
            """
            
            result = self.db.execute_query(summary_sql)
            return result[0] if result else {}
            
        except Exception as e:
            print(f"Error getting financial summary: {e}")
            return {}
        finally:
            self.db.disconnect()


def main():
    """Main function to fetch financial data."""
    print("NASDAQ Financial Data Processing")
    print("=" * 50)
    
    processor = FinancialDataProcessor()
    
    # Process financial data for a small sample (limit to 5 symbols for testing)
    results = processor.fetch_and_store_financials(limit=5)
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("FINANCIAL DATA SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = processor.get_financial_summary()
        if summary:
            print(f"Symbols with financial data: {summary.get('symbols_with_financials', 0)}")
            print(f"Symbols with income statements: {summary.get('symbols_with_income', 0)}")
            print(f"Symbols with balance sheets: {summary.get('symbols_with_balance', 0)}")
            print(f"Symbols with cash flow: {summary.get('symbols_with_cashflow', 0)}")
            print(f"Symbols with financial ratios: {summary.get('symbols_with_ratios', 0)}")
            print(f"Symbols with annual data: {summary.get('symbols_with_annual', 0)}")
            print(f"Symbols with quarterly data: {summary.get('symbols_with_quarterly', 0)}")
            print(f"Total financial records: {summary.get('total_financial_records', 0)}")
            print(f"Unique reporting periods: {summary.get('unique_periods', 0)}")
            print(f"Unique line items: {summary.get('unique_line_items', 0)}")


if __name__ == "__main__":
    main()
