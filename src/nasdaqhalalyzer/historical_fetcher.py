"""
NASDAQ Historical Data Fetcher

Fetches historical daily stock price data (OHLCV) from NASDAQ API and stores in PostgreSQL database.
Supports date range queries and handles incomplete data gracefully.
"""

import re
import json
import os
import sys
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any, List, Tuple
from decimal import Decimal, InvalidOperation
from dateutil import parser as date_parser

from .api import NasdaqAPI
from .database import DatabaseManager
from .config import config


class HistoricalDataProcessor:
    """Processes and stores NASDAQ historical price data."""
    
    def __init__(self):
        self.api = NasdaqAPI()
        self.db = DatabaseManager()
        
        # Create logs directory only
        self.logs_dir = os.path.join(os.getcwd(), 'logs')
        os.makedirs(self.logs_dir, exist_ok=True)
        
        # Setup single log file for all terminal output
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.log_file_path = os.path.join(self.logs_dir, f'historical_fetcher_{timestamp}.log')
        
        # Create a custom print function that logs to file
        self.original_print = print
        self._setup_logging()
    
    def _setup_logging(self):
        """Setup logging to capture all terminal output to a single log file."""
        def logged_print(*args, **kwargs):
            # Print to terminal as normal
            self.original_print(*args, **kwargs)
            
            # Also write to log file
            try:
                # Convert all arguments to strings and join them
                message = ' '.join(str(arg) for arg in args)
                timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                with open(self.log_file_path, 'a', encoding='utf-8') as f:
                    f.write(f"[{timestamp}] {message}\n")
            except Exception:
                pass  # Don't let logging errors break the main functionality
        
        # Replace the global print function
        import builtins
        builtins.print = logged_print
        
        # Print initial log file info to both terminal and log
        self.original_print(f"📝 Logging all output to: {self.log_file_path}")
        logged_print(f"📝 Historical Fetcher Session Started")
        logged_print(f"📝 Log File: {self.log_file_path}")
    
    def cleanup_logging(self):
        """Restore original print function."""
        import builtins
        builtins.print = self.original_print
    
    def log_api_call(self, symbol: str, url: str, response_data: Optional[Dict[str, Any]]):
        """Log API call information to the main log file."""
        print(f"API Call - {symbol}")
        print(f"URL: {url}")
        print(f"Response Status: {'Success' if response_data else 'Failed'}")
        if response_data:
            total_records = response_data.get('data', {}).get('totalRecords', 0)
            print(f"Total Records: {total_records}")
        print("-" * 80)
    
    def clean_price_field(self, price_str: Optional[str]) -> Optional[Decimal]:
        """Convert price string like '$172.96' to Decimal."""
        if not price_str or price_str.strip() in ['', '--', 'N/A', 'n/a']:
            return None
        try:
            cleaned = price_str.replace('$', '').strip()
            value = Decimal(cleaned)
            return value if value > 0 else None
        except (InvalidOperation, ValueError):
            return None
    
    def clean_volume_field(self, volume_str: Optional[str]) -> Optional[int]:
        """Convert volume string like '122,316,792' to integer."""
        if not volume_str or volume_str.strip() in ['', '--', 'N/A', 'n/a']:
            return None
        try:
            cleaned = volume_str.replace(',', '').strip()
            value = int(cleaned)
            return value if value >= 0 else None
        except (ValueError, TypeError):
            return None
    
    def parse_trade_date(self, date_str: Optional[str]) -> Optional[date]:
        """Parse trade date from various formats."""
        if not date_str or date_str.strip() in ['', '--', 'N/A']:
            return None
        try:
            parsed_date = date_parser.parse(date_str.strip())
            return parsed_date.date()
        except Exception:
            return None
    
    def validate_price_relationships(self, open_price: Optional[Decimal], high_price: Optional[Decimal], 
                                   low_price: Optional[Decimal], close_price: Optional[Decimal]) -> bool:
        """Validate logical relationships between OHLC prices."""
        if high_price is not None and low_price is not None:
            if high_price < low_price:
                return False
        return True
    
    def create_historical_table(self) -> bool:
        """Create the historical_prices table if it doesn't exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS historical_prices (
            symbol VARCHAR(20) NOT NULL,
            trade_date DATE NOT NULL,
            open_price DECIMAL(15,4),
            high_price DECIMAL(15,4),
            low_price DECIMAL(15,4),
            close_price DECIMAL(15,4),
            volume BIGINT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (symbol, trade_date),
            FOREIGN KEY (symbol) REFERENCES stocks(symbol) ON DELETE CASCADE
        );
        
        CREATE INDEX IF NOT EXISTS idx_historical_symbol ON historical_prices(symbol);
        CREATE INDEX IF NOT EXISTS idx_historical_date ON historical_prices(trade_date);
        """
        
        try:
            self.db.execute_insert(create_table_sql)
            print("✓ Historical prices table created/verified")
            return True
        except Exception as e:
            print(f"✗ Failed to create historical prices table: {e}")
            return False
    
    def process_historical_record(self, symbol: str, record: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Process a single historical price record."""
        trade_date = self.parse_trade_date(record.get('date'))
        if not trade_date:
            return None
        
        open_price = self.clean_price_field(record.get('open'))
        high_price = self.clean_price_field(record.get('high'))
        low_price = self.clean_price_field(record.get('low'))
        close_price = self.clean_price_field(record.get('close'))
        volume = self.clean_volume_field(record.get('volume'))
        
        if not self.validate_price_relationships(open_price, high_price, low_price, close_price):
            return None
        
        if all(p is None for p in [open_price, high_price, low_price, close_price]):
            return None
        
        return {
            'symbol': symbol.upper(),
            'trade_date': trade_date,
            'open_price': open_price,
            'high_price': high_price,
            'low_price': low_price,
            'close_price': close_price,
            'volume': volume
        }
    
    def insert_historical_records(self, records: List[Dict[str, Any]]) -> int:
        """Insert historical price records into database using batch processing for better performance."""
        if not records:
            return 0
        
        # Prepare batch data
        batch_data = []
        for record in records:
            batch_data.append((
                record['symbol'],
                record['trade_date'],
                record['open_price'],
                record['high_price'],
                record['low_price'],
                record['close_price'],
                record['volume']
            ))
        
        return self.batch_insert_historical_records(batch_data)
    
    def batch_insert_historical_records(self, batch_data: List[tuple]) -> int:
        """Perform high-performance batch insert of historical records."""
        if not batch_data:
            return 0
        
        insert_sql = """
        INSERT INTO historical_prices (
            symbol, trade_date, open_price, high_price, low_price, 
            close_price, volume
        ) VALUES %s
        ON CONFLICT (symbol, trade_date)
        DO UPDATE SET
            open_price = EXCLUDED.open_price,
            high_price = EXCLUDED.high_price,
            low_price = EXCLUDED.low_price,
            close_price = EXCLUDED.close_price,
            volume = EXCLUDED.volume,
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
        INSERT INTO historical_prices (
            symbol, trade_date, open_price, high_price, low_price, 
            close_price, volume
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s
        ) ON CONFLICT (symbol, trade_date)
        DO UPDATE SET
            open_price = EXCLUDED.open_price,
            high_price = EXCLUDED.high_price,
            low_price = EXCLUDED.low_price,
            close_price = EXCLUDED.close_price,
            volume = EXCLUDED.volume,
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
    
    def fetch_historical_data(self, symbol: str, from_date: str, to_date: str) -> Optional[Dict[str, Any]]:
        """
        Fetch historical data from NASDAQ API for given symbol and date range.
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            from_date: Start date in YYYY-MM-DD format
            to_date: End date in YYYY-MM-DD format
        
        Returns:
            Dictionary containing the API response data, or None if error
        """
        try:
            # Construct the API call
            historical_data = self.api.get_historical_data(symbol, from_date, to_date)
            
            # Log the API call details with constructed URL (corrected parameter order)
            base_url = "https://api.nasdaq.com/api/quote"
            encoded_symbol = self.api.encode_symbol(symbol)
            full_url = f"{base_url}/{encoded_symbol}/historical?assetclass=stocks&fromdate={from_date}&limit=9999&todate={to_date}&random=10"
            
            self.log_api_call(symbol, full_url, historical_data)
            
            if not historical_data:
                print(f"  No response from NASDAQ API for {symbol}")
                return None
            
            return historical_data
            
        except Exception as e:
            print(f"  Error fetching historical data for {symbol}: {e}")
            return None

    def process_symbol_historical(self, symbol: str, from_date: str, to_date: str) -> Dict[str, int]:
        """Process historical data for a single symbol with performance optimization."""
        import time
        start_time = time.time()
        
        print(f"Processing historical data for {symbol} ({from_date} to {to_date})...")
        
        # Fetch data from API
        api_start = time.time()
        api_response = self.fetch_historical_data(symbol, from_date, to_date)
        api_time = time.time() - api_start
        
        if not api_response or 'data' not in api_response or not api_response['data']:
            print(f"✗ No data for {symbol} (API time: {api_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 1}
        
        data = api_response['data']
        trades_table = data.get('tradesTable', {})
        rows = trades_table.get('rows', [])
        
        if not rows:
            print(f"✗ No price records for {symbol} (API time: {api_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 1}
        
        print(f"  Processing {len(rows)} price records for {symbol} (API time: {api_time:.2f}s)")
        
        # Process records with batch optimization
        process_start = time.time()
        processed_records = []
        
        # Use list comprehension for better performance
        for row in rows:
            if row and isinstance(row, dict):
                processed_record = self.process_historical_record(symbol, row)
                if processed_record:
                    processed_records.append(processed_record)
        
        process_time = time.time() - process_start
        
        if processed_records:
            # Database insertion with timing
            db_start = time.time()
            successful = self.insert_historical_records(processed_records)
            db_time = time.time() - db_start
            total_time = time.time() - start_time
            
            print(f"✓ Inserted {successful}/{len(processed_records)} historical records for {symbol}")
            print(f"  Performance: API={api_time:.2f}s, Processing={process_time:.2f}s, DB={db_time:.2f}s, Total={total_time:.2f}s")
            
            return {'processed': len(processed_records), 'successful': successful, 'failed': len(processed_records) - successful}
        else:
            total_time = time.time() - start_time
            print(f"✗ No valid records processed for {symbol} (Total time: {total_time:.2f}s)")
            return {'processed': 0, 'successful': 0, 'failed': 1}
    
    def get_symbol_date_range(self, symbol: str, user_from_date: Optional[str] = None, 
                             user_to_date: Optional[str] = None) -> Tuple[str, str, str]:
        """Determine the appropriate date range for a symbol."""
        if user_from_date and user_to_date:
            return user_from_date, user_to_date, 'user_override'
        
        to_date = user_to_date or datetime.now().strftime('%Y-%m-%d')
        
        # Check existing data
        data_check_query = """
        SELECT 
            MIN(trade_date) as earliest_date,
            MAX(trade_date) as last_date,
            COUNT(*) as total_records
        FROM historical_prices 
        WHERE symbol = %s
        """
        
        try:
            result = self.db.execute_query(data_check_query, (symbol,))
            if result and result[0]['total_records'] and result[0]['total_records'] > 0:
                earliest_date = result[0]['earliest_date']
                last_date = result[0]['last_date']
                total_records = result[0]['total_records']
                
                if earliest_date and last_date:
                    data_span_years = (last_date - earliest_date).days / 365.25
                    
                    print(f"  {symbol}: Found {total_records} existing records spanning {data_span_years:.1f} years")
                    print(f"  {symbol}: Latest data: {last_date}")
                    
                    # If symbol has ANY existing data, do incremental update from latest date
                    # Only exception: if user specifically provided both from_date and to_date
                    if not (user_from_date and user_to_date):
                        # Check if data is already reasonably up-to-date
                        # Allow up to 5 days lag to account for weekends and market holidays
                        current_date = datetime.now().date()
                        days_behind = (current_date - last_date).days
                        
                        if days_behind <= 5:  # Within 5 days is considered up-to-date
                            print(f"  {symbol}: Already up-to-date (latest: {last_date}, {days_behind} days behind)")
                            return last_date.strftime('%Y-%m-%d'), to_date, 'up_to_date'
                        
                        # Data is more than 5 days old - do incremental update
                        next_day = last_date + timedelta(days=1)
                        from_date = next_day.strftime('%Y-%m-%d')
                        
                        print(f"  {symbol}: Incremental update from {from_date} to {to_date} ({days_behind} days behind)")
                        return from_date, to_date, 'incremental'
                    else:
                        # User override case - use their specified dates
                        print(f"  {symbol}: User-specified date range override")
                        return user_from_date, user_to_date, 'user_override'
            
            # No existing data - fetch full 10 years (same month/day, 10 years earlier)
            to_date_obj = datetime.now()
            ten_years_ago = to_date_obj.replace(year=to_date_obj.year - 10)
            from_date = user_from_date or ten_years_ago.strftime('%Y-%m-%d')
            print(f"  {symbol}: No existing data - fetching full 10 years ({from_date} to {to_date})")
            return from_date, to_date, 'full_10_years'
            
        except Exception as e:
            print(f"  {symbol}: Error checking existing data ({e}) - defaulting to 10 years")
            # Default to 10 years (same month/day, 10 years earlier)
            to_date_obj = datetime.now()
            ten_years_ago = to_date_obj.replace(year=to_date_obj.year - 10)
            from_date = user_from_date or ten_years_ago.strftime('%Y-%m-%d')
            return from_date, to_date, 'full_10_years'

    def fetch_and_store_historical(self, symbols: Optional[List[str]] = None, 
                                 from_date: Optional[str] = None,
                                 to_date: Optional[str] = None,
                                 limit: int = 10,
                                 fetch_all: bool = False) -> Dict[str, Any]:
        """
        Fetch and store historical data for multiple symbols.
        Intelligently handles new vs existing symbols:
        - New symbols: Fetch 10 years of data
        - Existing symbols: Fetch from last available date to avoid duplicates
        
        Args:
            symbols: List of symbols to process, or None to auto-select
            from_date: Start date override (YYYY-MM-DD format)
            to_date: End date override (YYYY-MM-DD format)
            limit: Maximum number of symbols to process if auto-selecting
            fetch_all: If True, process all symbols without limit
        """
        print("NASDAQ Historical Data Fetcher")
        print("=" * 50)
        
        # Connect to database
        if not self.db.connect():
            return {'processed': 0, 'successful': 0, 'failed': 0}
        
        try:
            # Create table if needed
            if not self.create_historical_table():
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            # Adjust limit if fetch_all is True
            if fetch_all:
                limit = 10000  # High limit to get all symbols
                print("Fetching historical data for ALL symbols...")
            
            # Get symbols to process
            if symbols is None:
                if from_date and to_date:
                    # User specified date range - process all symbols
                    query = """
                    SELECT DISTINCT symbol 
                    FROM stocks 
                    ORDER BY symbol 
                    LIMIT %s
                    """
                    results = self.db.execute_query(query, (limit,))
                    symbols = [row['symbol'] for row in results] if results else []
                else:
                    # Auto-select symbols that need updates
                    query = """
                    SELECT DISTINCT s.symbol 
                    FROM stocks s 
                    LEFT JOIN historical_prices h ON s.symbol = h.symbol 
                    WHERE h.symbol IS NULL 
                       OR h.symbol NOT IN (
                           SELECT symbol FROM historical_prices 
                           WHERE trade_date >= CURRENT_DATE - INTERVAL '7 days'
                       )
                    ORDER BY s.symbol 
                    LIMIT %s
                    """
                    results = self.db.execute_query(query, (limit,))
                    symbols = [row['symbol'] for row in results] if results else []
            
            if not symbols:
                print("✓ No symbols need historical data processing")
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            print(f"✓ Processing {len(symbols)} symbols for historical data")
            
            # Process each symbol with intelligent date range
            total_processed = 0
            total_successful = 0
            total_failed = 0
            
            for symbol in symbols:
                try:
                    # Determine appropriate date range for this symbol
                    symbol_from_date, symbol_to_date, strategy = self.get_symbol_date_range(
                        symbol, from_date, to_date
                    )
                    
                    # Skip if data is up to date
                    if strategy == 'up_to_date':
                        print(f"✓ {symbol} historical data is up to date")
                        continue
                    
                    # Log the strategy being used
                    if strategy == 'full_10_years':
                        print(f"📊 {symbol}: Fetching 10 years of data ({symbol_from_date} to {symbol_to_date})")
                    elif strategy == 'incremental':
                        print(f"🔄 {symbol}: Incremental update ({symbol_from_date} to {symbol_to_date})")
                    elif strategy == 'user_override':
                        print(f"🎯 {symbol}: User-specified range ({symbol_from_date} to {symbol_to_date})")
                    
                    results = self.process_symbol_historical(symbol, symbol_from_date, symbol_to_date)
                    total_processed += results['processed']
                    total_successful += results['successful']
                    total_failed += results['failed']
                    
                except Exception as e:
                    print(f"✗ Error processing {symbol}: {e}")
                    total_failed += 1
            
            print(f"\n✓ Historical data processing completed!")
            print(f"  Total Records Processed: {total_processed}")
            print(f"  Successful: {total_successful}")
            print(f"  Failed: {total_failed}")
            
            return {
                'processed': total_processed,
                'successful': total_successful,
                'failed': total_failed
            }
            
        except Exception as e:
            print(f"✗ Error during historical data processing: {e}")
            return {'processed': 0, 'successful': 0, 'failed': 0}
            
        finally:
            self.cleanup_logging()
            self.db.disconnect()
            self.api.close()
    
    def get_historical_summary(self) -> Dict[str, Any]:
        """Get summary statistics of historical data."""
        if not self.db.connect():
            return {}
            
        try:
            summary_sql = """
            SELECT 
                COUNT(DISTINCT symbol) as symbols_with_history,
                COUNT(*) as total_price_records,
                COUNT(CASE WHEN open_price IS NOT NULL THEN 1 END) as records_with_open,
                COUNT(CASE WHEN high_price IS NOT NULL THEN 1 END) as records_with_high,
                COUNT(CASE WHEN low_price IS NOT NULL THEN 1 END) as records_with_low,
                COUNT(CASE WHEN close_price IS NOT NULL THEN 1 END) as records_with_close,
                COUNT(CASE WHEN volume IS NOT NULL THEN 1 END) as records_with_volume,
                MIN(trade_date) as earliest_date,
                MAX(trade_date) as latest_date,
                AVG(CASE WHEN close_price IS NOT NULL THEN close_price END) as avg_close_price,
                AVG(CASE WHEN volume IS NOT NULL THEN volume END) as avg_volume
            FROM historical_prices
            """
            
            result = self.db.execute_query(summary_sql)
            return result[0] if result else {}
            
        except Exception as e:
            print(f"Error getting historical summary: {e}")
            return {}
        finally:
            self.cleanup_logging()
            self.db.disconnect()


def main():
    """Main function to fetch historical data with command-line argument support."""
    import argparse
    import sys
    
    parser = argparse.ArgumentParser(description='NASDAQ Historical Data Fetcher')
    parser.add_argument('--symbols', type=str, nargs='*',
                       help='Specific stock symbols to fetch (space or comma separated)')
    parser.add_argument('--from-date', type=str,
                       help='Start date for historical data (YYYY-MM-DD format)')
    parser.add_argument('--to-date', type=str,
                       help='End date for historical data (YYYY-MM-DD format)')
    parser.add_argument('--limit', type=int, default=3,
                       help='Maximum number of symbols to process (default: 3)')
    parser.add_argument('--all', action='store_true',
                       help='Fetch historical data for ALL symbols')
    
    args = parser.parse_args()
    
    # Parse symbols if provided
    symbols = None
    if args.symbols:
        symbols = []
        for symbol_arg in args.symbols:
            # Split by comma in case user provided comma-separated list
            symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
        # Remove empty strings
        symbols = [s for s in symbols if s]
    
    print("NASDAQ Historical Data Processing")
    print("=" * 50)
    
    processor = HistoricalDataProcessor()
    
    print(f"📝 Session log file: {processor.log_file_path}")
    print("=" * 50)
    
    # Process historical data with intelligent date range selection
    results = processor.fetch_and_store_historical(
        symbols=symbols,
        from_date=getattr(args, 'from_date', None),
        to_date=getattr(args, 'to_date', None),
        limit=args.limit,
        fetch_all=args.all
    )
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("HISTORICAL DATA SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = processor.get_historical_summary()
        if summary:
            print(f"Symbols with historical data: {summary.get('symbols_with_history', 0)}")
            print(f"Total price records: {summary.get('total_price_records', 0)}")
            print(f"Records with open prices: {summary.get('records_with_open', 0)}")
            print(f"Records with high prices: {summary.get('records_with_high', 0)}")
            print(f"Records with low prices: {summary.get('records_with_low', 0)}")
            print(f"Records with close prices: {summary.get('records_with_close', 0)}")
            print(f"Records with volume: {summary.get('records_with_volume', 0)}")
            
            if summary.get('earliest_date') and summary.get('latest_date'):
                print(f"Date range: {summary['earliest_date']} to {summary['latest_date']}")
                
            if summary.get('avg_close_price'):
                print(f"Average close price: ${summary['avg_close_price']:.2f}")
                
            if summary.get('avg_volume'):
                print(f"Average volume: {summary['avg_volume']:,.0f}")
    
    print("\n" + "=" * 50)
    print("INTELLIGENT DATA FETCHING FEATURES:")
    print("- New symbols: Automatically fetch 10 years of historical data")
    print("- Existing symbols: Incremental updates from last available date")
    print("- Duplicate prevention: ON CONFLICT DO UPDATE ensures no duplicates")
    print("- Date range optimization: Skip symbols already up-to-date")
    print("=" * 50)


if __name__ == "__main__":
    main()
