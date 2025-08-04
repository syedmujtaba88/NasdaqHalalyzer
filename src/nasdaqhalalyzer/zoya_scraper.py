#!/usr/bin/env python3
"""
NASDAQ Halalyzer - Zoya Finance Compliance Scraper

A scraper for fetching Islamic compliance status from Zoya Finance.
Follows the same pattern as other data processors in the system.
"""

import os
import sys
import json
import logging
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import psycopg2
import psycopg2.extras
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from lxml import html
import time

# Add project root to path for imports
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@dataclass
class ZoyaComplianceData:
    """Data class for Zoya compliance information"""
    symbol: str
    found_on_zoya: bool
    compliance_status: Optional[str]
    compliance_url: Optional[str]
    scraped_date: datetime
    raw_html_snippet: Optional[str] = None
    error_message: Optional[str] = None

class ZoyaScraper:
    """Zoya Finance Compliance Data Scraper following the standard pattern"""
    
    def __init__(self):
        """Initialize the scraper with database connection and session settings"""
        self.db_config = {
            'host': os.getenv('DB_HOST', 'localhost'),
            'port': os.getenv('DB_PORT', '5432'),
            'database': os.getenv('DB_NAME', 'NasdaqHalalyzer'),
            'user': os.getenv('DB_USER', 'NasdaqHalalyzer'),
            'password': os.getenv('DB_PASSWORD')
        }
        
        # Get schema from environment
        self.db_schema = os.getenv('DB_SCHEMA', 'NasdaqHalalyzer')
        
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        self.zoya_base_url = "https://zoya.finance/stocks"
        # Using direct requests instead of session to match working simple script
        
        # Configure retry strategy for robustness
        retry_strategy = Retry(
            total=2,
            backoff_factor=0.3,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        
    def get_database_connection(self) -> psycopg2.extensions.connection:
        """Create and return database connection"""
        try:
            conn_params = {
                'host': self.db_config['host'],
                'port': self.db_config['port'], 
                'database': self.db_config['database'],
                'user': self.db_config['user'],
                'password': self.db_config['password']
            }
            conn = psycopg2.connect(**conn_params)
            conn.autocommit = False
            
            # Don't set search path - use fully qualified table names instead
            return conn
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            raise
    
    def get_symbols_for_processing(self, symbols: Optional[List[str]] = None, 
                                  limit: int = 10, fetch_all: bool = False, 
                                  force_update: bool = False) -> List[str]:
        """
        Get list of symbols to process Zoya compliance data for
        
        Args:
            symbols: Specific symbols to process (if provided)
            limit: Maximum number of symbols to return
            fetch_all: If True, return all eligible symbols
            force_update: If True, include symbols with recent data
            
        Returns:
            List of symbols to process
        """
        if symbols:
            return symbols
        
        conn = None
        try:
            conn = self.get_database_connection()
            cursor = conn.cursor()
            
            # Simple query to get symbols - use schema-qualified table names
            if fetch_all:
                # For --all option, get all symbols without LIMIT
                query = """
                    SELECT DISTINCT s.symbol 
                    FROM "NasdaqHalalyzer".stocks s 
                    WHERE s.symbol IS NOT NULL 
                    AND LENGTH(s.symbol) <= 5
                    AND s.symbol NOT LIKE '%.%'
                    ORDER BY s.symbol
                """
                cursor.execute(query)
            else:
                # For limited queries, use LIMIT
                query = """
                    SELECT DISTINCT s.symbol 
                    FROM "NasdaqHalalyzer".stocks s 
                    WHERE s.symbol IS NOT NULL 
                    AND LENGTH(s.symbol) <= 5
                    AND s.symbol NOT LIKE '%.%'
                    ORDER BY s.symbol 
                    LIMIT %s
                """
                cursor.execute(query, (limit,))
            
            results = cursor.fetchall()
            
            # Extract symbols from results efficiently
            symbols_list = [str(row[0]).strip() for row in results if row and row[0]]
            
            return symbols_list
                
        except Exception as e:
            logger.error(f"Error getting symbols for processing: {e}")
            raise
        finally:
            if conn:
                conn.close()
    
    def scrape_zoya_compliance(self, symbol: str) -> ZoyaComplianceData:
        """
        Scrape compliance status for a symbol from Zoya Finance
        """
        url = f"{self.zoya_base_url}/{symbol.lower()}"
        
        try:
            response = requests.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            
            # Parse HTML content using lxml for XPath support
            tree = html.fromstring(response.content)
            
            # Use the exact XPath to find compliance status
            xpath = '/html/body/div[2]/div/div/div[1]/div[1]/div[1]/h2/a'
            elements = tree.xpath(xpath)
            
            if elements:
                element = elements[0]
                compliance_status = element.text_content().strip() if element.text_content() else None
                raw_html_snippet = str(html.tostring(element, encoding='unicode'))
                
                return ZoyaComplianceData(
                    symbol=symbol,
                    found_on_zoya=True,
                    compliance_status=compliance_status,
                    compliance_url=url,
                    scraped_date=datetime.now(),
                    raw_html_snippet=raw_html_snippet
                )
            else:
                return ZoyaComplianceData(
                    symbol=symbol,
                    found_on_zoya=True,
                    compliance_status=None,
                    compliance_url=url,
                    scraped_date=datetime.now(),
                    error_message="Compliance status element not found"
                )
                
        except Exception as e:
            return ZoyaComplianceData(
                symbol=symbol,
                found_on_zoya=False,
                compliance_status=None,
                compliance_url=url,
                scraped_date=datetime.now(),
                error_message=str(e)
            )
    
    def save_compliance_data_to_database(self, compliance_data: ZoyaComplianceData) -> bool:
        """Save compliance data to database"""
        conn = None
        try:
            conn = self.get_database_connection()
            cursor = conn.cursor()
            
            sql = """
                INSERT INTO zoya_compliance (
                    symbol, found_on_zoya, compliance_status, compliance_url,
                    scraped_date, raw_html_snippet, error_message
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s
                ) ON CONFLICT (symbol) 
                DO UPDATE SET
                    found_on_zoya = EXCLUDED.found_on_zoya,
                    compliance_status = EXCLUDED.compliance_status,
                    compliance_url = EXCLUDED.compliance_url,
                    scraped_date = EXCLUDED.scraped_date,
                    raw_html_snippet = EXCLUDED.raw_html_snippet,
                    error_message = EXCLUDED.error_message
            """
            
            cursor.execute(sql, (
                compliance_data.symbol,
                compliance_data.found_on_zoya,
                compliance_data.compliance_status,
                compliance_data.compliance_url,
                compliance_data.scraped_date,
                compliance_data.raw_html_snippet,
                compliance_data.error_message
            ))
            
            conn.commit()
            return True
            
        except Exception as e:
            if conn:
                conn.rollback()
            return False
        finally:
            if conn:
                conn.close()
    
    def process_symbol(self, symbol: str) -> Dict[str, Any]:
        """
        Process compliance data for a single symbol
        
        Args:
            symbol: Stock symbol to process
            
        Returns:
            Dict with processing results
        """
        start_time = time.time()
        
        try:
            logger.info(f"Starting Zoya compliance processing for {symbol}")
            
            # Scrape compliance data
            compliance_data = self.scrape_zoya_compliance(symbol)
            
            # Save to database
            success = self.save_compliance_data_to_database(compliance_data)
            
            processing_time = time.time() - start_time
            
            if success:
                logger.info(f"✓ Processed {symbol} in {processing_time:.2f}s - Found: {compliance_data.found_on_zoya}, Status: {compliance_data.compliance_status}")
                return {
                    'symbol': symbol,
                    'success': True,
                    'found_on_zoya': compliance_data.found_on_zoya,
                    'compliance_status': compliance_data.compliance_status,
                    'processing_time': processing_time
                }
            else:
                logger.error(f"✗ Failed to save data for {symbol} in {processing_time:.2f}s")
                return {
                    'symbol': symbol,
                    'success': False,
                    'found_on_zoya': False,
                    'compliance_status': None,
                    'processing_time': processing_time
                }
                
        except Exception as e:
            processing_time = time.time() - start_time
            logger.error(f"✗ Error processing {symbol} in {processing_time:.2f}s: {e}")
            return {
                'symbol': symbol,
                'success': False,
                'found_on_zoya': False,
                'compliance_status': None,
                'processing_time': processing_time,
                'error': str(e)
            }
    
    def fetch_and_store_zoya_compliance(self, symbols: Optional[List[str]] = None, 
                                      limit: int = 10, fetch_all: bool = False,
                                      force_update: bool = False) -> Dict[str, Any]:
        """
        Main method to fetch and store Zoya compliance data
        
        Args:
            symbols: Specific symbols to process (if provided)
            limit: Maximum number of symbols to process
            fetch_all: If True, process all eligible symbols
            force_update: If True, update symbols with recent data
            
        Returns:
            Dictionary with processing results
        """
        start_time = time.time()
        
        # Get symbols to process
        symbols_to_process = self.get_symbols_for_processing(
            symbols=symbols, 
            limit=limit, 
            fetch_all=fetch_all,
            force_update=force_update
        )
        
        if not symbols_to_process:
            logger.warning("No symbols to process")
            return {
                'successful': 0,
                'failed': 0,
                'total': 0,
                'symbols_processed': [],
                'processing_time': 0
            }
        
        logger.info(f"Processing Zoya compliance data for {len(symbols_to_process)} symbols")
        
        successful = 0
        failed = 0
        symbols_processed = []
        symbol_times = []
        results_summary = {
            'found_on_zoya': 0,
            'not_found_on_zoya': 0,
            'compliant': 0,
            'non_compliant': 0,
            'status_unknown': 0
        }
        
        for i, symbol in enumerate(symbols_to_process, 1):
            symbol_start = time.time()
            print(f"\n[{i}/{len(symbols_to_process)}] Processing Zoya compliance for {symbol}...")
            
            try:
                result = self.process_symbol(symbol)
                symbol_time = time.time() - symbol_start
                symbol_times.append(symbol_time)
                
                if result['success']:
                    successful += 1
                    symbols_processed.append(symbol)
                    
                    # Update summary statistics
                    if result['found_on_zoya']:
                        results_summary['found_on_zoya'] += 1
                        if result['compliance_status']:
                            status_lower = result['compliance_status'].lower()
                            if 'compliant' in status_lower and 'non' not in status_lower:
                                results_summary['compliant'] += 1
                            elif 'non-compliant' in status_lower or 'haram' in status_lower:
                                results_summary['non_compliant'] += 1
                            else:
                                results_summary['status_unknown'] += 1
                        else:
                            results_summary['status_unknown'] += 1
                    else:
                        results_summary['not_found_on_zoya'] += 1
                    
                    print(f"✓ Processed {symbol} in {symbol_time:.2f}s - Found: {result['found_on_zoya']}, Status: {result['compliance_status']}")
                else:
                    failed += 1
                    print(f"✗ Failed to process {symbol} in {symbol_time:.2f}s")
                
                # Natural delay from processing - no artificial delay needed
                
                # Progress updates every 50 symbols for better performance
                if i % 50 == 0 or i == len(symbols_to_process):
                    elapsed = time.time() - start_time
                    rate = (i / elapsed) * 60 if elapsed > 0 else 0
                    print(f"  Progress: {i}/{len(symbols_to_process)} symbols ({rate:.1f}/min)")
                
            except Exception as e:
                symbol_time = time.time() - symbol_start
                symbol_times.append(symbol_time)
                failed += 1
                print(f"✗ Error processing {symbol} in {symbol_time:.2f}s: {e}")
        
        processing_time = time.time() - start_time
        avg_time_per_symbol = sum(symbol_times) / len(symbol_times) if symbol_times else 0
        
        # Performance Summary
        print(f"\n{'='*50}")
        print(f"ZOYA COMPLIANCE SCRAPING COMPLETED")
        print(f"{'='*50}")
        print(f"Total symbols processed: {len(symbols_to_process)}")
        print(f"Successful: {successful}")
        print(f"Failed: {failed}")
        print(f"")
        print(f"COMPLIANCE RESULTS:")
        print(f"Found on Zoya: {results_summary['found_on_zoya']}")
        print(f"Compliant: {results_summary['compliant']}")
        print(f"Non-compliant: {results_summary['non_compliant']}")
        print(f"")
        print(f"PERFORMANCE:")
        print(f"Total time: {processing_time:.2f}s")
        print(f"Rate: {successful/processing_time:.2f} symbols/sec")
        
        results = {
            'successful': successful,
            'failed': failed,
            'total': len(symbols_to_process),
            'symbols_processed': symbols_processed,
            'processing_time': processing_time,
            'compliance_summary': results_summary
        }
        
        logger.info(f"Zoya compliance scraping completed: {successful} successful, {failed} failed")
        
        return results
    
    def close_session(self):
        """Clean up resources - using direct requests, no session to close"""
        pass
    
    def get_zoya_compliance_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get summary statistics for Zoya compliance data in database
        
        Returns:
            Dictionary with summary statistics
        """
        conn = None
        try:
            conn = self.get_database_connection()
            cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
            
            # Get overall statistics
            cursor.execute("""
                SELECT 
                    COUNT(*) as total_symbols_checked,
                    COUNT(CASE WHEN found_on_zoya = true THEN 1 END) as found_on_zoya,
                    COUNT(CASE WHEN found_on_zoya = false THEN 1 END) as not_found_on_zoya,
                    COUNT(CASE WHEN compliance_status IS NOT NULL THEN 1 END) as symbols_with_status,
                    COUNT(CASE WHEN compliance_status ILIKE '%compliant%' AND compliance_status NOT ILIKE '%non%' THEN 1 END) as compliant_count,
                    COUNT(CASE WHEN compliance_status ILIKE '%non-compliant%' OR compliance_status ILIKE '%haram%' THEN 1 END) as non_compliant_count,
                    MIN(scraped_date) as earliest_scrape,
                    MAX(scraped_date) as latest_scrape,
                    COUNT(CASE WHEN error_message IS NOT NULL THEN 1 END) as symbols_with_errors
                FROM zoya_compliance
            """)
            
            result = cursor.fetchone()
            if not result:
                return None
            
            summary = dict(result)
            
            # Get compliance status breakdown
            cursor.execute("""
                SELECT 
                    compliance_status,
                    COUNT(*) as count
                FROM zoya_compliance
                WHERE compliance_status IS NOT NULL
                GROUP BY compliance_status
                ORDER BY count DESC
                LIMIT 20
            """)
            
            status_breakdown = {row['compliance_status']: row['count'] for row in cursor.fetchall()}
            summary['status_breakdown'] = status_breakdown
            
            return summary
            
        except Exception as e:
            logger.error(f"Error getting Zoya compliance summary: {e}")
            return None
        finally:
            if conn:
                conn.close()
