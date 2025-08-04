"""
NASDAQ Stock Data Fetcher

Fetches stock listing data from NASDAQ API and stores it in PostgreSQL database.
Implements the stocks table schema as defined in stocks_table_design.md
"""

import json
import re
from datetime import datetime
from typing import Optional, Dict, Any, List
from decimal import Decimal, InvalidOperation

from .api import NasdaqAPI
from .database import DatabaseManager
from .config import config


class StockDataProcessor:
    """Processes and stores NASDAQ stock listing data."""
    
    def __init__(self):
        self.api = NasdaqAPI()
        self.db = DatabaseManager()
        
    def clean_price(self, price_str: Optional[str]) -> Optional[Decimal]:
        """Convert price string like '$120.18' to Decimal."""
        if not price_str or price_str in ['', 'N/A', '--']:
            return None
            
        try:
            # Remove $ prefix and any whitespace
            cleaned = price_str.replace('$', '').strip()
            return Decimal(cleaned)
        except (InvalidOperation, ValueError):
            print(f"Warning: Could not parse price '{price_str}'")
            return None
    
    def clean_market_cap(self, market_cap_str: Optional[str]) -> Optional[int]:
        """Convert market cap string like '34138899011.00' to integer."""
        if not market_cap_str or market_cap_str in ['', 'N/A', '--', '0.00']:
            return None
            
        try:
            # Remove any commas and convert to float first, then int
            cleaned = market_cap_str.replace(',', '').strip()
            return int(float(cleaned))
        except (ValueError, TypeError):
            print(f"Warning: Could not parse market cap '{market_cap_str}'")
            return None
    
    def clean_ipo_year(self, ipo_year_str: Optional[str]) -> Optional[int]:
        """Convert IPO year string to integer, handle empty strings."""
        if not ipo_year_str or ipo_year_str.strip() == '':
            return None
            
        try:
            return int(ipo_year_str.strip())
        except (ValueError, TypeError):
            print(f"Warning: Could not parse IPO year '{ipo_year_str}'")
            return None
    
    def clean_text(self, text_str: Optional[str]) -> Optional[str]:
        """Clean text fields, convert empty strings to None."""
        if not text_str or text_str.strip() == '':
            return None
        return text_str.strip()
    
    def process_stock_record(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process raw API data into database-ready format."""
        processed = {
            'symbol': raw_data.get('symbol', '').strip().upper(),
            'name': self.clean_text(raw_data.get('name')),
            'price': self.clean_price(raw_data.get('lastsale')),
            'market_cap': self.clean_market_cap(raw_data.get('marketCap')),
            'country': self.clean_text(raw_data.get('country')),
            'ipo_year': self.clean_ipo_year(raw_data.get('ipoyear')),
            'sector': self.clean_text(raw_data.get('sector')),
            'industry': self.clean_text(raw_data.get('industry')),
            'url': self.clean_text(raw_data.get('url'))
        }
        
        return processed
    
    def create_stocks_table(self) -> bool:
        """Create the stocks table if it doesn't exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS stocks (
            symbol VARCHAR(20) PRIMARY KEY,
            name TEXT,
            price DECIMAL(15,4),
            market_cap BIGINT,
            country VARCHAR(100),
            ipo_year INTEGER,
            sector VARCHAR(100),
            industry TEXT,
            url VARCHAR(500),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
        
        try:
            self.db.execute_insert(create_table_sql)
            print("✓ Stocks table ready")
            return True
        except Exception as e:
            print(f"✗ Failed to create stocks table: {e}")
            return False
    
    def batch_upsert_stocks(self, stock_data_list: List[Dict[str, Any]]) -> int:
        """Perform high-performance batch upsert of stock records."""
        if not stock_data_list:
            return 0
        
        # Prepare batch data
        batch_data = []
        for stock in stock_data_list:
            batch_data.append((
                stock['symbol'],
                stock['name'],
                stock['price'],
                stock['market_cap'],
                stock['country'],
                stock['ipo_year'],
                stock['sector'],
                stock['industry'],
                stock['url']
            ))
        
        upsert_sql = """
        INSERT INTO stocks (
            symbol, name, price, market_cap, country, ipo_year, 
            sector, industry, url
        ) VALUES %s
        ON CONFLICT (symbol) 
        DO UPDATE SET
            name = EXCLUDED.name,
            price = EXCLUDED.price,
            market_cap = EXCLUDED.market_cap,
            country = EXCLUDED.country,
            ipo_year = EXCLUDED.ipo_year,
            sector = EXCLUDED.sector,
            industry = EXCLUDED.industry,
            url = EXCLUDED.url,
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
                    upsert_sql,
                    batch_data,
                    template=None,
                    page_size=1000  # Process in chunks of 1000 records
                )
                self.db.connection.commit()
                return len(batch_data)
                
        except Exception as e:
            print(f"  Batch upsert failed: {e}")
            if self.db.connection:
                self.db.connection.rollback()
            
            # Fallback to individual inserts if batch fails
            print("  Falling back to individual upserts...")
            return self.fallback_individual_upserts(stock_data_list)
    
    def fallback_individual_upserts(self, stock_data_list: List[Dict[str, Any]]) -> int:
        """Fallback method for individual upserts if batch upsert fails."""
        successful = 0
        for stock_data in stock_data_list:
            if self.upsert_stock(stock_data):
                successful += 1
        return successful
    
    def upsert_stock(self, stock_data: Dict[str, Any]) -> bool:
        """Insert or update a single stock record."""
        upsert_sql = """
        INSERT INTO stocks (
            symbol, name, price, market_cap, country, ipo_year, 
            sector, industry, url, created_at, updated_at
        ) VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s, %s, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        ON CONFLICT (symbol) 
        DO UPDATE SET
            name = EXCLUDED.name,
            price = EXCLUDED.price,
            market_cap = EXCLUDED.market_cap,
            country = EXCLUDED.country,
            ipo_year = EXCLUDED.ipo_year,
            sector = EXCLUDED.sector,
            industry = EXCLUDED.industry,
            url = EXCLUDED.url,
            updated_at = CURRENT_TIMESTAMP
        """
        
        try:
            params = (
                stock_data['symbol'],
                stock_data['name'],
                stock_data['price'],
                stock_data['market_cap'],
                stock_data['country'],
                stock_data['ipo_year'],
                stock_data['sector'],
                stock_data['industry'],
                stock_data['url']
            )
            
            self.db.execute_insert(upsert_sql, params)
            return True
            
        except Exception as e:
            print(f"✗ Failed to upsert stock {stock_data.get('symbol', 'UNKNOWN')}: {e}")
            return False
    
    def fetch_and_store_stocks(self, limit: int = 25, offset: int = 0, fetch_all: bool = False) -> Dict[str, int]:
        """
        Fetch stock data from NASDAQ API and store in database with performance optimization.
        
        Args:
            limit: Number of records to fetch
            offset: Starting offset for pagination
            fetch_all: If True, fetch all available stocks without limit
            
        Returns:
            Dict with counts of processed, successful, and failed records
        """
        import time
        start_time = time.time()
        
        # Adjust limit if fetch_all is True
        if fetch_all:
            limit = 10000  # High limit to get all stocks
            print("Fetching ALL available stock data...")
        else:
            print(f"Fetching stock data (limit={limit}, offset={offset})...")
        
        # Connect to database
        if not self.db.connect():
            return {'processed': 0, 'successful': 0, 'failed': 0}
        
        try:
            # Ensure table exists
            if not self.create_stocks_table():
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            # Fetch data from API with timing
            api_start = time.time()
            endpoint = "screener/stocks"
            params = {
                "tableonly": "false",
                "limit": limit,
                "offset": offset,
                "download": "true"
            }
            
            api_response = self.api.make_request(endpoint, params)
            api_time = time.time() - api_start
            
            if not api_response:
                print("✗ Failed to fetch data from API")
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            # Extract stock data from response
            if 'data' not in api_response or 'rows' not in api_response['data']:
                print("✗ Unexpected API response structure")
                print(f"Response keys: {list(api_response.keys())}")
                return {'processed': 0, 'successful': 0, 'failed': 0}
            
            stock_rows = api_response['data']['rows']
            print(f"✓ Received {len(stock_rows)} stock records from API (API time: {api_time:.2f}s)")
            
            # Process all stocks with timing
            process_start = time.time()
            processed_stocks = []
            processed = 0
            failed = 0
            
            for raw_stock in stock_rows:
                processed += 1
                
                # Process the raw data
                processed_stock = self.process_stock_record(raw_stock)
                
                # Skip if no symbol
                if not processed_stock['symbol']:
                    print(f"Warning: Skipping record {processed} - no symbol")
                    failed += 1
                    continue
                
                processed_stocks.append(processed_stock)
            
            process_time = time.time() - process_start
            
            # Batch insert with timing
            if processed_stocks:
                db_start = time.time()
                successful = self.batch_upsert_stocks(processed_stocks)
                db_time = time.time() - db_start
                total_time = time.time() - start_time
                
                print(f"✓ Stock data processing completed!")
                print(f"  Performance: API={api_time:.2f}s, Processing={process_time:.2f}s, DB={db_time:.2f}s, Total={total_time:.2f}s")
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
                print(f"✗ No valid stock records processed (Total time: {total_time:.2f}s)")
                return {'processed': processed, 'successful': 0, 'failed': failed}
            
        except Exception as e:
            print(f"✗ Error during stock data processing: {e}")
            return {'processed': 0, 'successful': 0, 'failed': 0}
            
        finally:
            self.db.disconnect()
            self.api.close()
    
    def get_stock_summary(self) -> Dict[str, Any]:
        """Get summary statistics of stored stock data."""
        if not self.db.connect():
            return {}
            
        try:
            summary_sql = """
            SELECT 
                COUNT(*) as total_stocks,
                COUNT(CASE WHEN price IS NOT NULL THEN 1 END) as stocks_with_price,
                COUNT(CASE WHEN market_cap IS NOT NULL THEN 1 END) as stocks_with_market_cap,
                COUNT(CASE WHEN sector IS NOT NULL THEN 1 END) as stocks_with_sector,
                COUNT(CASE WHEN ipo_year IS NOT NULL THEN 1 END) as stocks_with_ipo_year,
                MIN(ipo_year) as earliest_ipo,
                MAX(ipo_year) as latest_ipo,
                COUNT(DISTINCT sector) as unique_sectors,
                COUNT(DISTINCT country) as unique_countries
            FROM stocks
            """
            
            result = self.db.execute_query(summary_sql)
            return result[0] if result else {}
            
        except Exception as e:
            print(f"Error getting stock summary: {e}")
            return {}
        finally:
            self.db.disconnect()


def main():
    """Main function to fetch and store stock data."""
    print("NASDAQ Stock Data Fetcher")
    print("=" * 50)
    
    processor = StockDataProcessor()
    
    # Fetch initial batch of stocks
    results = processor.fetch_and_store_stocks(limit=100, offset=0)
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("DATABASE SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = processor.get_stock_summary()
        if summary:
            print(f"Total stocks in database: {summary.get('total_stocks', 0)}")
            print(f"Stocks with price data: {summary.get('stocks_with_price', 0)}")
            print(f"Stocks with market cap: {summary.get('stocks_with_market_cap', 0)}")
            print(f"Unique sectors: {summary.get('unique_sectors', 0)}")
            print(f"Unique countries: {summary.get('unique_countries', 0)}")
            
            if summary.get('earliest_ipo') and summary.get('latest_ipo'):
                print(f"IPO year range: {summary['earliest_ipo']} - {summary['latest_ipo']}")


if __name__ == "__main__":
    main()
