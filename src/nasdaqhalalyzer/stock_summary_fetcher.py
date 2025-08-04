"""
NASDAQ Stock Summary Data Fetcher

Fetches detailed stock summary data from NASDAQ API and enhances existing stock records.
Implements the enhanced fields from stocks_table_design.md
"""

import json
import re
from datetime import datetime, date
from typing import Optional, Dict, Any, List
from decimal import Decimal, InvalidOperation
from dateutil import parser as date_parser

from .api import NasdaqAPI
from .database import DatabaseManager
from .config import config


class StockSummaryProcessor:
    """Processes and stores NASDAQ stock summary data to enhance existing stock records."""
    
    def __init__(self):
        self.api = NasdaqAPI()
        self.db = DatabaseManager()
    
    def clean_price_field(self, price_str: Optional[str]) -> Optional[Decimal]:
        """Convert price string like '$190.00' to Decimal."""
        if not price_str or price_str in ['', 'N/A', '--', 'N/A']:
            return None
            
        try:
            # Remove $ prefix and any whitespace
            cleaned = price_str.replace('$', '').strip()
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            print(f"Warning: Could not parse price '{price_str}'")
            return None
    
    def clean_volume_field(self, volume_str: Optional[str]) -> Optional[int]:
        """Convert volume string like '122,316,792' to integer."""
        if not volume_str or volume_str in ['', 'N/A', '--']:
            return None
            
        try:
            # Remove commas and convert to int
            cleaned = volume_str.replace(',', '').strip()
            return int(cleaned)
        except (ValueError, TypeError):
            print(f"Warning: Could not parse volume '{volume_str}'")
            return None
    
    def clean_percentage_field(self, percentage_str: Optional[str]) -> Optional[Decimal]:
        """Convert percentage string like '0.02%' to decimal."""
        if not percentage_str or percentage_str in ['', 'N/A', '--']:
            return None
            
        try:
            # Remove % suffix and convert to decimal
            cleaned = percentage_str.replace('%', '').strip()
            # Convert to decimal (e.g., "0.02" -> 0.0002)
            return Decimal(cleaned) / 100
        except (InvalidOperation, ValueError):
            print(f"Warning: Could not parse percentage '{percentage_str}'")
            return None
    
    def parse_52_week_range(self, range_str: Optional[str]) -> tuple[Optional[Decimal], Optional[Decimal]]:
        """Parse 52-week high/low range like '$174.25/$86.62' into separate values."""
        if not range_str or range_str in ['', 'N/A', '--']:
            return None, None
            
        try:
            # Split on '/' and clean each part
            parts = range_str.split('/')
            if len(parts) != 2:
                print(f"Warning: Unexpected 52-week range format '{range_str}'")
                return None, None
            
            high = self.clean_price_field(parts[0].strip())
            low = self.clean_price_field(parts[1].strip())
            return high, low
            
        except Exception as e:
            print(f"Warning: Could not parse 52-week range '{range_str}': {e}")
            return None, None
    
    def parse_date_field(self, date_str: Optional[str]) -> Optional[date]:
        """Parse date string like 'Jun 11, 2025' to date."""
        if not date_str or date_str in ['', 'N/A', '--']:
            return None
            
        try:
            # Use dateutil parser for flexible date parsing
            return date_parser.parse(date_str).date()
        except Exception as e:
            print(f"Warning: Could not parse date '{date_str}': {e}")
            return None
    
    def extract_nested_value(self, data: Dict[str, Any], key_path: str) -> Optional[str]:
        """Extract nested value from API response like 'Exchange.value'."""
        try:
            keys = key_path.split('.')
            current = data
            for key in keys:
                if isinstance(current, dict) and key in current:
                    current = current[key]
                else:
                    return None
            return str(current) if current is not None else None
        except Exception:
            return None
    
    def process_summary_record(self, symbol: str, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process raw API summary data into database-ready format."""
        
        # The data is nested under 'summaryData'
        summary_data = raw_data.get('summaryData', {})
        
        # Handle case where summaryData is None or missing
        if not summary_data or not isinstance(summary_data, dict):
            print(f"Warning: No valid summary data for {symbol}")
            # Return empty processed record with just the symbol
            return {
                'symbol': symbol.upper(),
                'exchange': None,
                'one_year_target': None,
                'share_volume': None,
                'average_volume': None,
                'previous_close': None,
                'fifty_two_week_high': None,
                'fifty_two_week_low': None,
                'market_cap_summary': None,
                'annualized_dividend': None,
                'ex_dividend_date': None,
                'dividend_payment_date': None,
                'current_yield': None
            }
        
        # Extract nested values from the API response
        exchange = self.extract_nested_value(summary_data, 'Exchange.value')
        one_year_target = self.extract_nested_value(summary_data, 'OneYrTarget.value')
        share_volume = self.extract_nested_value(summary_data, 'ShareVolume.value')
        average_volume = self.extract_nested_value(summary_data, 'AverageVolume.value')
        previous_close = self.extract_nested_value(summary_data, 'PreviousClose.value')
        fifty_two_week_range = self.extract_nested_value(summary_data, 'FiftTwoWeekHighLow.value')
        market_cap = self.extract_nested_value(summary_data, 'MarketCap.value')
        annualized_dividend = self.extract_nested_value(summary_data, 'AnnualizedDividend.value')
        ex_dividend_date = self.extract_nested_value(summary_data, 'ExDividendDate.value')
        dividend_payment_date = self.extract_nested_value(summary_data, 'DividendPaymentDate.value')
        current_yield = self.extract_nested_value(summary_data, 'Yield.value')
        
        # Parse 52-week high/low range
        fifty_two_week_high, fifty_two_week_low = self.parse_52_week_range(fifty_two_week_range)
        
        # Process all fields
        processed = {
            'symbol': symbol.upper(),
            'exchange': exchange.strip() if exchange else None,
            'one_year_target': self.clean_price_field(one_year_target),
            'share_volume': self.clean_volume_field(share_volume),
            'average_volume': self.clean_volume_field(average_volume),
            'previous_close': self.clean_price_field(previous_close),
            'fifty_two_week_high': fifty_two_week_high,
            'fifty_two_week_low': fifty_two_week_low,
            'market_cap_summary': self.clean_volume_field(market_cap),  # Different from listing API
            'annualized_dividend': self.clean_price_field(annualized_dividend),
            'ex_dividend_date': self.parse_date_field(ex_dividend_date),
            'dividend_payment_date': self.parse_date_field(dividend_payment_date),
            'current_yield': self.clean_percentage_field(current_yield)
        }
        
        return processed
    
    def enhance_stocks_table(self) -> bool:
        """Add enhancement columns to the existing stocks table."""
        enhance_table_sql = """
        ALTER TABLE stocks 
        ADD COLUMN IF NOT EXISTS exchange VARCHAR(20),
        ADD COLUMN IF NOT EXISTS one_year_target DECIMAL(15,4),
        ADD COLUMN IF NOT EXISTS share_volume BIGINT,
        ADD COLUMN IF NOT EXISTS average_volume BIGINT,
        ADD COLUMN IF NOT EXISTS previous_close DECIMAL(15,4),
        ADD COLUMN IF NOT EXISTS fifty_two_week_high DECIMAL(15,4),
        ADD COLUMN IF NOT EXISTS fifty_two_week_low DECIMAL(15,4),
        ADD COLUMN IF NOT EXISTS market_cap_summary BIGINT,
        ADD COLUMN IF NOT EXISTS annualized_dividend DECIMAL(10,4),
        ADD COLUMN IF NOT EXISTS ex_dividend_date DATE,
        ADD COLUMN IF NOT EXISTS dividend_payment_date DATE,
        ADD COLUMN IF NOT EXISTS current_yield DECIMAL(8,4)
        """
        
        try:
            self.db.execute_insert(enhance_table_sql)
            print("✓ Stocks table enhanced with summary fields")
            return True
        except Exception as e:
            print(f"✗ Failed to enhance stocks table: {e}")
            return False
    
    def batch_update_stock_summaries(self, summary_records: List[Dict[str, Any]]) -> int:
        """
        Batch update multiple stock summary records for high performance.
        
        Args:
            summary_records: List of processed summary data dictionaries
            
        Returns:
            Number of successfully updated records
        """
        if not summary_records:
            return 0
        
        # Prepare batch data for execute_values
        batch_data = []
        for summary in summary_records:
            batch_data.append((
                summary['exchange'],
                summary['one_year_target'],
                summary['share_volume'],
                summary['average_volume'],
                summary['previous_close'],
                summary['fifty_two_week_high'],
                summary['fifty_two_week_low'],
                summary['market_cap_summary'],
                summary['annualized_dividend'],
                summary['ex_dividend_date'],
                summary['dividend_payment_date'],
                summary['current_yield'],
                summary['symbol']  # WHERE condition
            ))
        
        # Batch update SQL using a temporary table approach with proper type casting
        batch_update_sql = """
        UPDATE stocks AS s SET
            exchange = v.exchange::VARCHAR(20),
            one_year_target = v.one_year_target::DECIMAL(15,4),
            share_volume = v.share_volume::BIGINT,
            average_volume = v.average_volume::BIGINT,
            previous_close = v.previous_close::DECIMAL(15,4),
            fifty_two_week_high = v.fifty_two_week_high::DECIMAL(15,4),
            fifty_two_week_low = v.fifty_two_week_low::DECIMAL(15,4),
            market_cap_summary = v.market_cap_summary::BIGINT,
            annualized_dividend = v.annualized_dividend::DECIMAL(10,4),
            ex_dividend_date = v.ex_dividend_date::DATE,
            dividend_payment_date = v.dividend_payment_date::DATE,
            current_yield = v.current_yield::DECIMAL(8,4),
            updated_at = CURRENT_TIMESTAMP
        FROM (VALUES %s) AS v(
            exchange, one_year_target, share_volume, average_volume, 
            previous_close, fifty_two_week_high, fifty_two_week_low, 
            market_cap_summary, annualized_dividend, ex_dividend_date, 
            dividend_payment_date, current_yield, symbol
        )
        WHERE s.symbol = v.symbol
        """
        
        try:
            if not self.db.connection:
                raise Exception("No database connection")
            
            from psycopg2.extras import execute_values
            
            with self.db.connection.cursor() as cursor:
                # Use execute_values for high-performance batch update
                execute_values(
                    cursor,
                    batch_update_sql,
                    batch_data,
                    template=None,
                    page_size=1000  # Process in chunks of 1000
                )
                
                # Get number of affected rows
                updated_count = cursor.rowcount
                self.db.connection.commit()
                
                print(f"✓ Batch updated {updated_count} stock summary records")
                return updated_count
                
        except Exception as e:
            # Rollback the transaction
            if self.db.connection:
                self.db.connection.rollback()
            print(f"✗ Batch update failed: {e}")
            print("  Falling back to individual updates...")
            return self.fallback_individual_updates(summary_records)
    
    def fallback_individual_updates(self, summary_records: List[Dict[str, Any]]) -> int:
        """
        Fallback method to update records individually if batch update fails.
        
        Args:
            summary_records: List of processed summary data dictionaries
            
        Returns:
            Number of successfully updated records
        """
        successful = 0
        
        for summary in summary_records:
            try:
                if self.update_stock_summary(summary):
                    successful += 1
            except Exception as e:
                print(f"✗ Failed to update {summary.get('symbol', 'UNKNOWN')}: {e}")
                continue
        
        print(f"✓ Individual updates completed: {successful}/{len(summary_records)} successful")
        return successful

    def update_stock_summary(self, summary_data: Dict[str, Any]) -> bool:
        """Update a stock record with summary data."""
        update_sql = """
        UPDATE stocks SET
            exchange = %s,
            one_year_target = %s,
            share_volume = %s,
            average_volume = %s,
            previous_close = %s,
            fifty_two_week_high = %s,
            fifty_two_week_low = %s,
            market_cap_summary = %s,
            annualized_dividend = %s,
            ex_dividend_date = %s,
            dividend_payment_date = %s,
            current_yield = %s,
            updated_at = CURRENT_TIMESTAMP
        WHERE symbol = %s
        """
        
        try:
            params = (
                summary_data['exchange'],
                summary_data['one_year_target'],
                summary_data['share_volume'],
                summary_data['average_volume'],
                summary_data['previous_close'],
                summary_data['fifty_two_week_high'],
                summary_data['fifty_two_week_low'],
                summary_data['market_cap_summary'],
                summary_data['annualized_dividend'],
                summary_data['ex_dividend_date'],
                summary_data['dividend_payment_date'],
                summary_data['current_yield'],
                summary_data['symbol']
            )
            
            self.db.execute_insert(update_sql, params)
            return True
            
        except Exception as e:
            print(f"✗ Failed to update stock summary {summary_data.get('symbol', 'UNKNOWN')}: {e}")
            return False
    
    def get_stocks_for_enhancement(self, limit: int = 100, fetch_all: bool = False) -> List[str]:
        """Get list of stock symbols that need summary enhancement."""
        # Don't create a new connection - use the existing one
        try:
            if fetch_all:
                # When fetch_all is True, get ALL stocks regardless of enhancement status
                query = """
                SELECT symbol 
                FROM stocks 
                ORDER BY symbol 
                LIMIT %s
                """
            else:
                # Default behavior: only get stocks that don't have summary data yet
                query = """
                SELECT symbol 
                FROM stocks 
                WHERE exchange IS NULL 
                ORDER BY symbol 
                LIMIT %s
                """
            
            results = self.db.execute_query(query, (limit,))
            return [row['symbol'] for row in results] if results else []
            
        except Exception as e:
            print(f"Error getting stocks for enhancement: {e}")
            return []
    
    def fetch_and_enhance_stocks(self, symbols: Optional[List[str]] = None, limit: int = 100, fetch_all: bool = False) -> Dict[str, int]:
        """
        Fetch stock summary data and enhance existing records with performance optimization.
        
        Args:
            symbols: List of specific symbols to enhance, or None to auto-select
            limit: Maximum number of stocks to process if auto-selecting
            fetch_all: If True, enhance all stocks without summary data
            
        Returns:
            Dict with counts of processed, successful, and failed records
        """
        import time
        start_time = time.time()
        
        # Adjust limit if fetch_all is True
        if fetch_all:
            limit = 10000  # High limit to get all stocks
            print("Enhancing ALL stocks with summary data...")
        else:
            print(f"Enhancing stock data with summary information (limit={limit})...")
        
        # Connect to database
        if not self.db.connect():
            return {'processed': 0, 'successful': 0, 'failed': 0}
        
        try:
            # Ensure enhancement columns exist
            if not self.enhance_stocks_table():
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            # Get symbols to process with timing
            symbol_start = time.time()
            if symbols is None:
                symbols = self.get_stocks_for_enhancement(limit, fetch_all)
                if not symbols:
                    if fetch_all:
                        print("✓ No stocks found in database")
                    else:
                        print("✓ No stocks need summary enhancement")
                    return {'processed': 0, 'successful': 0, 'failed': 0}
            symbol_time = time.time() - symbol_start
            
            print(f"✓ Processing {len(symbols)} stocks for summary enhancement (Query time: {symbol_time:.2f}s)")
            
            # Process symbols with timing
            api_start = time.time()
            processed_summaries = []
            processed = 0
            failed = 0
            
            for symbol in symbols:
                processed += 1
                
                try:
                    # Fetch summary data from API using the proper method
                    api_response = self.api.get_stock_summary(symbol)
                    
                    # If the symbol contains a forward slash and we get no response, 
                    # try alternative formats
                    if not api_response and '/' in symbol:
                        # Try with dot notation (some APIs use BRK.A instead of BRK/A)
                        alt_symbol = symbol.replace('/', '.')
                        api_response = self.api.get_stock_summary(alt_symbol)
                        
                        # If that doesn't work, try with dash
                        if not api_response:
                            alt_symbol = symbol.replace('/', '-')
                            api_response = self.api.get_stock_summary(alt_symbol)
                    
                    if not api_response:
                        print(f"✗ Failed to fetch summary for {symbol} - No API response")
                        failed += 1
                        continue
                    
                    # Check if we have the expected data structure
                    if 'data' not in api_response:
                        print(f"✗ Unexpected API response structure for {symbol}")
                        failed += 1
                        continue
                    
                    # Process the summary data
                    processed_summary = self.process_summary_record(symbol, api_response['data'])
                    processed_summaries.append(processed_summary)
                    
                    # Show progress for every 10 processed
                    if processed % 10 == 0:
                        print(f"  Processed {processed}/{len(symbols)} symbols...")
                        
                except Exception as e:
                    print(f"✗ Error processing {symbol}: {e}")
                    failed += 1
                    continue
            
            api_time = time.time() - api_start
            
            # Batch update with timing
            if processed_summaries:
                db_start = time.time()
                successful = self.batch_update_stock_summaries(processed_summaries)
                db_time = time.time() - db_start
                total_time = time.time() - start_time
                
                print(f"✓ Stock summary enhancement completed!")
                print(f"  Performance: Query={symbol_time:.2f}s, API={api_time:.2f}s, DB={db_time:.2f}s, Total={total_time:.2f}s")
                print(f"  Processed: {processed}")
                print(f"  Successful: {successful}")
                print(f"  Failed: {failed}")
                
                if successful > 0:
                    records_per_second = successful / total_time
                    print(f"  Processing rate: {records_per_second:.1f} records/second")
                
                return {
                    'processed': processed,
                    'successful': successful,
                    'failed': failed
                }
            else:
                total_time = time.time() - start_time
                print(f"✗ No valid summary records processed (Total time: {total_time:.2f}s)")
                return {'processed': processed, 'successful': 0, 'failed': failed}
            
        except Exception as e:
            print(f"✗ Error during summary enhancement: {e}")
            return {'processed': 0, 'successful': 0, 'failed': 0}
            
        finally:
            self.db.disconnect()
            self.api.close()
    
    def get_enhancement_summary(self) -> Dict[str, Any]:
        """Get summary statistics of enhanced stock data."""
        if not self.db.connect():
            return {}
            
        try:
            summary_sql = """
            SELECT 
                COUNT(*) as total_stocks,
                COUNT(CASE WHEN exchange IS NOT NULL THEN 1 END) as stocks_with_exchange,
                COUNT(CASE WHEN one_year_target IS NOT NULL THEN 1 END) as stocks_with_target,
                COUNT(CASE WHEN share_volume IS NOT NULL THEN 1 END) as stocks_with_volume,
                COUNT(CASE WHEN fifty_two_week_high IS NOT NULL THEN 1 END) as stocks_with_52week,
                COUNT(CASE WHEN annualized_dividend IS NOT NULL THEN 1 END) as stocks_with_dividend,
                COUNT(DISTINCT exchange) as unique_exchanges
            FROM stocks
            """
            
            result = self.db.execute_query(summary_sql)
            return result[0] if result else {}
            
        except Exception as e:
            print(f"Error getting enhancement summary: {e}")
            return {}
        finally:
            self.db.disconnect()


def main():
    """Main function to enhance stock data with summary information."""
    print("NASDAQ Stock Summary Enhancement")
    print("=" * 50)
    
    processor = StockSummaryProcessor()
    
    # Enhance stocks with summary data (limit to 50 for testing)
    results = processor.fetch_and_enhance_stocks(limit=50)
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("ENHANCEMENT SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = processor.get_enhancement_summary()
        if summary:
            print(f"Total stocks in database: {summary.get('total_stocks', 0)}")
            print(f"Stocks with exchange data: {summary.get('stocks_with_exchange', 0)}")
            print(f"Stocks with price targets: {summary.get('stocks_with_target', 0)}")
            print(f"Stocks with volume data: {summary.get('stocks_with_volume', 0)}")
            print(f"Stocks with 52-week data: {summary.get('stocks_with_52week', 0)}")
            print(f"Stocks with dividend data: {summary.get('stocks_with_dividend', 0)}")
            print(f"Unique exchanges: {summary.get('unique_exchanges', 0)}")


if __name__ == "__main__":
    main()
