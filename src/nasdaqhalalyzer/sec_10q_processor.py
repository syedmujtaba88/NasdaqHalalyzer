#!/usr/bin/env python3
"""
NASDAQ Halalyzer - SEC 10-Q Filing Processor

A processor for fetching and parsing SEC 10-Q quarterly filings.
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
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass
from bs4 import BeautifulSoup
from urllib.parse import urlparse, parse_qs
import re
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
class FilingInfo:
    """Data class for 10-Q filing information"""
    symbol: str
    company_name: str
    form_type: str
    filed_date: str
    period_ending: str
    html_url: str
    ref_id: Optional[str] = None
    cik: Optional[str] = None

@dataclass
class FinancialDetail:
    """Data class for financial statement line items"""
    statement_type: str
    section_name: str
    line_item: str
    current_amount: Optional[float]
    current_amount_text: str
    prior_amount: Optional[float]
    prior_amount_text: str
    prior_period_date: Optional[date]
    units: str = 'thousands'
    line_order: int = 0

@dataclass
class BusinessSegment:
    """Data class for business segment information"""
    segment_name: str
    revenue: Optional[float]
    revenue_text: str
    operating_income: Optional[float]
    operating_income_text: str
    assets: Optional[float]
    assets_text: str
    capital_expenditures: Optional[float]
    capital_expenditures_text: str
    depreciation: Optional[float]
    depreciation_text: str
    segment_type: str = 'operating'  # Valid enum values: customer, geographic, operating, product, service
    description: str = ''

class SEC10QProcessor:
    """SEC 10-Q Filing Data Processor following the standard pattern"""
    
    def __init__(self):
        """Initialize the processor with database connection and API settings"""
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
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Cache-Control': 'no-cache'
        }
        
        self.nasdaq_api_base = "https://api.nasdaq.com/api/company"
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
        # Configure session for better performance
        adapter = HTTPAdapter(
            pool_connections=10,
            pool_maxsize=20,
            max_retries=3,
            pool_block=False
        )
        self.session.mount('http://', adapter)
        self.session.mount('https://', adapter)
        
    def get_database_connection(self) -> psycopg2.extensions.connection:
        """Create and return database connection"""
        try:
            # Create connection without options first
            conn_params = {
                'host': self.db_config['host'],
                'port': self.db_config['port'], 
                'database': self.db_config['database'],
                'user': self.db_config['user'],
                'password': self.db_config['password']
            }
            conn = psycopg2.connect(**conn_params)
            conn.autocommit = False
            
            # Set search path after connection using DB_SCHEMA from env
            schema = os.getenv('DB_SCHEMA', 'public')
            cursor = conn.cursor()
            cursor.execute(f'SET search_path TO "{schema}"')
            cursor.close()
            
            return conn
        except Exception as e:
            logger.error(f"Database connection failed: {e}")
            raise
    
    def get_symbols_for_processing(self, symbols: Optional[List[str]] = None, 
                                  limit: int = 10, fetch_all: bool = False, 
                                  force_update: bool = False) -> List[str]:
        """
        Get list of symbols to process SEC 10-Q data for
        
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
            
            # Base query for stocks that exist in our database
            base_query = """
                SELECT DISTINCT s.symbol 
                FROM stocks s 
                WHERE s.symbol IS NOT NULL 
                AND LENGTH(s.symbol) <= 5
            """
            
            if not force_update:
                # Exclude symbols with recent 10-Q data (within last 3 months)
                base_query += """
                AND s.symbol NOT IN (
                    SELECT DISTINCT f.symbol 
                    FROM sec_10q_filings f 
                    WHERE f.extraction_date > %s
                )
                """
                
                cursor.execute(
                    base_query + " ORDER BY s.symbol LIMIT %s",
                    (datetime.now() - timedelta(days=90), limit if not fetch_all else 10000)
                )
            else:
                cursor.execute(
                    base_query + " ORDER BY s.symbol LIMIT %s",
                    (limit if not fetch_all else 10000,)
                )
            
            return [row[0] for row in cursor.fetchall()]
            
        except Exception as e:
            logger.error(f"Error getting symbols for processing: {e}")
            return []
        finally:
            if conn:
                conn.close()
    
    def fetch_10q_filing_urls(self, symbol: str) -> List[FilingInfo]:
        """
        Step 1: Fetch 10-Q filing URLs from NASDAQ API
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            
        Returns:
            List of FilingInfo objects for 10-Q filings
        """
        url = f"{self.nasdaq_api_base}/{symbol}/sec-filings"
        params = {
            'limit': 14,
            'sortColumn': 'filed',
            'sortOrder': 'desc',
            'IsQuoteMedia': 'true'
        }
        
        try:
            logger.info(f"Fetching SEC filings for {symbol}")
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if data.get('status', {}).get('rCode') != 200:
                logger.error(f"API error for {symbol}: {data.get('message', 'Unknown error')}")
                return []
            
            # Extract 10-Q filings from response
            filings = []
            
            # Only check the 'latest' section for the most recent filing of each type
            # This ensures we only get the latest 10-Q filing, not historical ones
            latest_filings = data.get('data', {}).get('latest', [])
            
            # Handle case where latest_filings might be None
            if latest_filings is None:
                latest_filings = []
            
            for latest_filing in latest_filings:
                if latest_filing and latest_filing.get('label') == '10-Q':
                    html_url = latest_filing.get('value')
                    if html_url:
                        # Parse reference ID and other details from URL
                        parsed_url = urlparse(html_url)
                        query_params = parse_qs(parsed_url.query)
                        ref_id = query_params.get('ref', [None])[0]
                        
                        # Extract filing details from URL parameters
                        company_name = query_params.get('companyName', [''])[0].replace('+', ' ')
                        filed_date = query_params.get('dateFiled', [''])[0]
                        
                        filing = FilingInfo(
                            symbol=symbol,
                            company_name=company_name,
                            form_type='10-Q',
                            filed_date=filed_date,
                            period_ending='',  # Not available in latest, we'll extract from HTML if needed
                            html_url=html_url,
                            ref_id=ref_id
                        )
                        filings.append(filing)
                        logger.info(f"Found latest 10-Q filing: {filing.filed_date}")
            
            logger.info(f"Found {len(filings)} latest 10-Q filing for {symbol}")
            return filings
            
        except requests.exceptions.RequestException as e:
            logger.error(f"HTTP error fetching filings for {symbol}: {e}")
            return []
        except Exception as e:
            logger.error(f"Error processing filings for {symbol}: {e}")
            return []
    
    def download_10q_html(self, filing: FilingInfo) -> Optional[str]:
        """
        Download HTML content of 10-Q filing
        
        Args:
            filing: FilingInfo object with HTML URL
            
        Returns:
            HTML content as string or None if failed
        """
        try:
            logger.info(f"Downloading 10-Q HTML for {filing.symbol} - {filing.filed_date}")
            response = self.session.get(filing.html_url, timeout=60)
            response.raise_for_status()
            
            # Check if we got HTML content
            content_type = response.headers.get('content-type', '').lower()
            if 'html' not in content_type:
                logger.warning(f"Unexpected content type: {content_type}")
            
            return response.text
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error downloading HTML for {filing.symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error processing HTML download for {filing.symbol}: {e}")
            return None
    
    def parse_filing_date(self, date_str: str) -> Optional[date]:
        """Parse filing date from various formats"""
        if not date_str:
            return None
            
        # Common date formats in SEC filings
        formats = ['%m/%d/%Y', '%Y-%m-%d', '%b %d, %Y', '%B %d, %Y']
        
        for fmt in formats:
            try:
                return datetime.strptime(date_str, fmt).date()
            except ValueError:
                continue
        
        logger.warning(f"Could not parse date: {date_str}")
        return None
    
    def extract_financial_amount(self, text: str) -> Tuple[Optional[float], str]:
        """
        Extract numerical amount from financial text
        
        Args:
            text: Financial text (e.g., "$1,234,567", "(1,234)", "1.2B")
            
        Returns:
            Tuple of (amount_as_float, original_text)
        """
        if not text or not isinstance(text, str):
            return None, ""
        
        original_text = text.strip()
        
        # Remove common non-numeric characters but preserve negative indicators
        clean_text = re.sub(r'[^\d.,()-]', '', text)
        
        # Handle parentheses as negative
        is_negative = '(' in text and ')' in text
        clean_text = clean_text.replace('(', '').replace(')', '')
        
        # Remove commas
        clean_text = clean_text.replace(',', '')
        
        try:
            amount = float(clean_text) if clean_text else None
            if amount is not None and is_negative:
                amount = -amount
                
            # Validate amount is within database precision limits (18,2)
            # Maximum value: 9,999,999,999,999,999.99 (10^16 - 1)
            if amount is not None and abs(amount) >= 10**16:
                logger.warning(f"Financial amount too large for database: {amount} (original: {original_text})")
                return None, original_text
                
            return amount, original_text
        except ValueError:
            return None, original_text
    
    def parse_10q_html_content(self, html_content: str, filing: FilingInfo) -> Tuple[List[FinancialDetail], List[BusinessSegment]]:
        """
        Step 2: Parse HTML content and extract financial data and business segments
        
        Args:
            html_content: Raw HTML content from 10-Q filing
            filing: FilingInfo object with metadata
            
        Returns:
            Tuple of (FinancialDetail objects, BusinessSegment objects)
        """
        try:
            soup = BeautifulSoup(html_content, 'lxml')
            financial_details = []
            business_segments = []
            
            # Find all tables in the document
            tables = soup.find_all('table')
            logger.info(f"Found {len(tables)} tables in 10-Q document")
            
            for table_idx, table in enumerate(tables):
                # Determine statement type based on context
                statement_type = self.identify_statement_type(table)
                
                if not statement_type:
                    continue
                
                logger.info(f"Processing {statement_type} table {table_idx + 1}")
                
                # Handle business segments separately
                if statement_type == 'business_segments':
                    segments = self.extract_business_segments(table, filing)
                    business_segments.extend(segments)
                    continue
                
                # Extract financial data from table rows for other statement types
                rows = table.find_all('tr')
                current_section = ""
                
                for row_idx, row in enumerate(rows):
                    cells = row.find_all(['td', 'th'])
                    
                    if len(cells) < 2:  # Need at least line item and one amount
                        continue
                    
                    # Get text content from first cell (line item)
                    line_item_text = self.clean_text(cells[0].get_text())
                    
                    if not line_item_text:
                        continue
                    
                    # Check if this is a section header
                    if self.is_section_header(line_item_text, cells[0]):
                        current_section = line_item_text
                        continue
                    
                    # Extract amounts from subsequent cells
                    current_amount = None
                    current_text = ""
                    prior_amount = None
                    prior_text = ""
                    
                    if len(cells) >= 2:
                        current_amount, current_text = self.extract_financial_amount(cells[1].get_text())
                    
                    if len(cells) >= 3:
                        prior_amount, prior_text = self.extract_financial_amount(cells[2].get_text())
                    
                    # Create financial detail record
                    detail = FinancialDetail(
                        statement_type=statement_type,
                        section_name=current_section,
                        line_item=line_item_text,
                        current_amount=current_amount,
                        current_amount_text=current_text,
                        prior_amount=prior_amount,
                        prior_amount_text=prior_text,
                        prior_period_date=None,  # Could be enhanced to parse prior period dates
                        units='thousands',  # Most SEC filings use thousands
                        line_order=row_idx
                    )
                    
                    financial_details.append(detail)
            
            logger.info(f"Extracted {len(financial_details)} financial line items and {len(business_segments)} business segments")
            return financial_details, business_segments
            
        except Exception as e:
            logger.error(f"Error parsing 10-Q HTML content: {e}")
            return [], []
    
    def identify_statement_type(self, table) -> Optional[str]:
        """
        Identify the type of financial statement from table context
        
        Args:
            table: BeautifulSoup table element
            
        Returns:
            Statement type string or None
        """
        # Look for context clues in surrounding text and table content
        context_text = ""
        
        # Check previous siblings for headings
        prev_elements = []
        current = table.previous_sibling
        count = 0
        while current and count < 10:
            if hasattr(current, 'get_text'):
                prev_elements.append(current.get_text())
            current = current.previous_sibling
            count += 1
        
        context_text = ' '.join(prev_elements).lower()
        
        # Pattern matching for statement types
        if any(phrase in context_text for phrase in [
            'consolidated statements of operations',
            'consolidated income statements',
            'statements of operations',
            'income statement',
            'operations and comprehensive'
        ]):
            return 'income_statement'
        
        elif any(phrase in context_text for phrase in [
            'consolidated balance sheets',
            'balance sheet',
            'consolidated statements of financial position',
            'statement of financial position'
        ]):
            return 'balance_sheet'
        
        elif any(phrase in context_text for phrase in [
            'consolidated statements of cash flows',
            'cash flow statement',
            'statement of cash flows',
            'cash flows'
        ]):
            return 'cash_flow_statement'
        
        elif any(phrase in context_text for phrase in [
            'stockholders\' equity',
            'shareholders\' equity',
            'statement of stockholders\' equity',
            'changes in equity'
        ]):
            return 'stockholders_equity'
        
        elif any(phrase in context_text for phrase in [
            'segment',
            'business segment',
            'reportable segment'
        ]):
            return 'business_segments'
        
        # If no clear identifier, try to infer from table content
        table_text = table.get_text().lower()
        
        if any(term in table_text for term in ['revenue', 'sales', 'cost of', 'gross profit', 'net income']):
            return 'income_statement'
        elif any(term in table_text for term in ['assets', 'liabilities', 'equity', 'total assets']):
            return 'balance_sheet'
        elif any(term in table_text for term in ['cash flows', 'operating activities', 'investing activities']):
            return 'cash_flow_statement'
        
        return None
    
    def is_section_header(self, text: str, cell) -> bool:
        """Check if a table row represents a section header"""
        if not text:
            return False
        
        # Check for formatting that suggests header
        if cell.find('b') or cell.find('strong'):
            return True
        
        # Check for common section header patterns
        header_patterns = [
            r'^[A-Z\s]+:$',  # ALL CAPS with colon
            r'^\s*[A-Z][a-z\s]+:$',  # Title case with colon
            r'^\s*TOTAL\s+',  # Total lines
            r'^\s*Current\s+assets',
            r'^\s*Non-current\s+assets',
            r'^\s*Current\s+liabilities',
            r'^\s*Operating\s+expenses'
        ]
        
        return any(re.match(pattern, text, re.IGNORECASE) for pattern in header_patterns)
    
    def clean_text(self, text: str) -> str:
        """Clean and normalize text content"""
        if not text:
            return ""
        
        # Remove extra whitespace and normalize
        text = ' '.join(text.split())
        
        # Remove common artifacts
        text = text.replace('\xa0', ' ')  # Non-breaking space
        text = text.replace('\u2014', '-')  # Em dash
        text = text.replace('\u2013', '-')  # En dash
        
        return text.strip()
    
    def extract_business_segments(self, table, filing: FilingInfo) -> List[BusinessSegment]:
        """
        Extract business segment data from a segment table
        
        Args:
            table: BeautifulSoup table element containing segment data
            filing: FilingInfo object with metadata
            
        Returns:
            List of BusinessSegment objects
        """
        segments = []
        
        try:
            rows = table.find_all('tr')
            if not rows:
                return segments
            
            # Find header row to identify column structure
            header_row = None
            header_cells = []
            
            for row in rows:
                cells = row.find_all(['th', 'td'])
                if len(cells) >= 3:  # Need at least 3 columns for segments
                    # Check if this looks like a header row
                    cell_texts = [self.clean_text(cell.get_text()).lower() for cell in cells]
                    if any(term in ' '.join(cell_texts) for term in ['segment', 'revenue', 'income', 'total']):
                        header_row = row
                        header_cells = cells
                        break
            
            if not header_row:
                logger.warning("Could not identify header row in business segment table")
                return segments
            
            # Parse header to understand column structure
            column_map = {}
            for i, cell in enumerate(header_cells):
                col_text = self.clean_text(cell.get_text()).lower()
                if i == 0 and ('segment' in col_text or col_text == ''):
                    column_map['segment_name'] = i
                elif 'revenue' in col_text or 'sales' in col_text:
                    column_map['revenue'] = i
                elif 'operating income' in col_text or 'operating profit' in col_text:
                    column_map['operating_income'] = i
                elif 'assets' in col_text:
                    column_map['assets'] = i
                elif 'capital expenditure' in col_text or 'capex' in col_text:
                    column_map['capital_expenditures'] = i
                elif 'depreciation' in col_text:
                    column_map['depreciation'] = i
            
            # Process data rows
            for row in rows:
                if row == header_row:
                    continue
                    
                cells = row.find_all(['td', 'th'])
                if len(cells) < 2:
                    continue
                
                # Get segment name from first column
                segment_name = self.clean_text(cells[0].get_text())
                
                if not segment_name or segment_name.lower() in ['total', 'consolidated', 'eliminations']:
                    continue
                
                # Extract financial data based on column mapping
                revenue = None
                revenue_text = ""
                operating_income = None
                operating_income_text = ""
                assets = None
                assets_text = ""
                capital_expenditures = None
                capital_expenditures_text = ""
                depreciation = None
                depreciation_text = ""
                
                # Extract values from identified columns
                if column_map.get('revenue') and column_map['revenue'] < len(cells):
                    revenue, revenue_text = self.extract_financial_amount(cells[column_map['revenue']].get_text())
                
                if column_map.get('operating_income') and column_map['operating_income'] < len(cells):
                    operating_income, operating_income_text = self.extract_financial_amount(cells[column_map['operating_income']].get_text())
                
                if column_map.get('assets') and column_map['assets'] < len(cells):
                    assets, assets_text = self.extract_financial_amount(cells[column_map['assets']].get_text())
                
                if column_map.get('capital_expenditures') and column_map['capital_expenditures'] < len(cells):
                    capital_expenditures, capital_expenditures_text = self.extract_financial_amount(cells[column_map['capital_expenditures']].get_text())
                
                if column_map.get('depreciation') and column_map['depreciation'] < len(cells):
                    depreciation, depreciation_text = self.extract_financial_amount(cells[column_map['depreciation']].get_text())
                
                # If no specific columns identified, try to extract from sequential columns
                if not column_map and len(cells) >= 2:
                    revenue, revenue_text = self.extract_financial_amount(cells[1].get_text())
                    if len(cells) >= 3:
                        operating_income, operating_income_text = self.extract_financial_amount(cells[2].get_text())
                    if len(cells) >= 4:
                        assets, assets_text = self.extract_financial_amount(cells[3].get_text())
                
                # Create business segment record
                segment = BusinessSegment(
                    segment_name=segment_name,
                    revenue=revenue,
                    revenue_text=revenue_text,
                    operating_income=operating_income,
                    operating_income_text=operating_income_text,
                    assets=assets,
                    assets_text=assets_text,
                    capital_expenditures=capital_expenditures,
                    capital_expenditures_text=capital_expenditures_text,
                    depreciation=depreciation,
                    depreciation_text=depreciation_text,
                    segment_type='operating',
                    description=f"Business segment data from {filing.symbol} 10-Q filing"
                )
                
                segments.append(segment)
            
            logger.info(f"Extracted {len(segments)} business segments from table")
            return segments
            
        except Exception as e:
            logger.error(f"Error extracting business segments: {e}")
            return segments
    
    def batch_insert_financial_details(self, batch_data: List[tuple]) -> int:
        """Perform high-performance batch insert of financial detail records."""
        if not batch_data:
            return 0
        
        # Remove duplicates based on the unique constraint (filing_id, statement_type, line_item)
        # Keep the last occurrence of each duplicate
        seen = set()
        unique_data = []
        for record in reversed(batch_data):
            key = (record[0], record[1], record[3])  # filing_id, statement_type, line_item
            if key not in seen:
                seen.add(key)
                unique_data.append(record)
        unique_data.reverse()  # Restore original order
        
        if len(unique_data) < len(batch_data):
            logger.info(f"Removed {len(batch_data) - len(unique_data)} duplicate records from batch")
        
        detail_sql = """
            INSERT INTO sec_10q_financial_details (
                filing_id, statement_type, section_name, line_item,
                line_item_order, current_period_amount, current_period_amount_text,
                prior_period_amount, prior_period_amount_text, units
            ) VALUES %s
            ON CONFLICT (filing_id, statement_type, line_item)
            DO UPDATE SET
                current_period_amount = EXCLUDED.current_period_amount,
                current_period_amount_text = EXCLUDED.current_period_amount_text,
                prior_period_amount = EXCLUDED.prior_period_amount,
                prior_period_amount_text = EXCLUDED.prior_period_amount_text,
                line_item_order = EXCLUDED.line_item_order
        """
        
        try:
            conn = self.get_database_connection()
            from psycopg2.extras import execute_values
            
            with conn.cursor() as cursor:
                # Use execute_values for high-performance batch insert
                execute_values(
                    cursor,
                    detail_sql,
                    unique_data,
                    template=None,
                    page_size=1000  # Process in chunks of 1000 records
                )
                conn.commit()
                return len(unique_data)
                
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Batch insert failed: {e}")
            # Fallback to individual inserts
            return self.fallback_individual_financial_inserts(unique_data)
        finally:
            if conn:
                conn.close()
    
    def fallback_individual_financial_inserts(self, batch_data: List[tuple]) -> int:
        """Fallback method for individual inserts if batch insert fails."""
        successful = 0
        try:
            conn = self.get_database_connection()
            detail_sql = """
                INSERT INTO sec_10q_financial_details (
                    filing_id, statement_type, section_name, line_item,
                    line_item_order, current_period_amount, current_period_amount_text,
                    prior_period_amount, prior_period_amount_text, units
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                ) ON CONFLICT (filing_id, statement_type, line_item)
                DO UPDATE SET
                    current_period_amount = EXCLUDED.current_period_amount,
                    current_period_amount_text = EXCLUDED.current_period_amount_text,
                    prior_period_amount = EXCLUDED.prior_period_amount,
                    prior_period_amount_text = EXCLUDED.prior_period_amount_text,
                    line_item_order = EXCLUDED.line_item_order
            """
            
            with conn.cursor() as cursor:
                for record in batch_data:
                    try:
                        cursor.execute(detail_sql, record)
                        successful += 1
                    except Exception as e:
                        logger.warning(f"Failed to insert individual record: {e}")
                        continue
                conn.commit()
                
        except Exception as e:
            logger.error(f"Fallback individual inserts failed: {e}")
            if conn:
                conn.rollback()
        finally:
            if conn:
                conn.close()
        
        return successful
    
    def save_business_segments_to_database(self, filing_id: int, business_segments: List[BusinessSegment]) -> int:
        """
        Save business segment data to database
        
        Args:
            filing_id: The filing ID to associate segments with
            business_segments: List of BusinessSegment objects
            
        Returns:
            Number of segments successfully saved
        """
        if not business_segments:
            return 0
        
        try:
            conn = self.get_database_connection()
            
            segment_sql = """
                INSERT INTO sec_10q_business_segments (
                    filing_id, segment_name, segment_type, net_revenues,
                    operating_income, total_assets, capital_expenditures,
                    depreciation_amortization, segment_description
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s
                ) ON CONFLICT (filing_id, segment_name, segment_type)
                DO UPDATE SET
                    net_revenues = EXCLUDED.net_revenues,
                    operating_income = EXCLUDED.operating_income,
                    total_assets = EXCLUDED.total_assets,
                    capital_expenditures = EXCLUDED.capital_expenditures,
                    depreciation_amortization = EXCLUDED.depreciation_amortization,
                    segment_description = EXCLUDED.segment_description
            """
            
            successful = 0
            with conn.cursor() as cursor:
                for segment in business_segments:
                    try:
                        cursor.execute(segment_sql, (
                            filing_id,
                            segment.segment_name,
                            segment.segment_type,
                            segment.revenue,  # Maps to net_revenues
                            segment.operating_income,
                            segment.assets,  # Maps to total_assets
                            segment.capital_expenditures,
                            segment.depreciation,  # Maps to depreciation_amortization
                            segment.description
                        ))
                        successful += 1
                    except Exception as e:
                        logger.warning(f"Failed to insert business segment '{segment.segment_name}': {e}")
                        continue
                
                conn.commit()
                logger.info(f"Successfully saved {successful}/{len(business_segments)} business segments")
                
            return successful
            
        except Exception as e:
            logger.error(f"Error saving business segments to database: {e}")
            if conn:
                conn.rollback()
            return 0
        finally:
            if conn:
                conn.close()
    
    def close_session(self):
        """Clean up resources"""
        if hasattr(self, 'session'):
            self.session.close()
    
    def save_filing_to_database(self, filing: FilingInfo, financial_details: List[FinancialDetail], business_segments: Optional[List[BusinessSegment]] = None) -> Optional[int]:
        """
        Save filing, financial details, and business segments to database
        
        Args:
            filing: FilingInfo object
            financial_details: List of FinancialDetail objects
            business_segments: List of BusinessSegment objects (optional)
            
        Returns:
            Filing ID if successful, None otherwise
        """
        conn = None
        try:
            conn = self.get_database_connection()
            cursor = conn.cursor()
            
            # Parse dates
            filing_date = self.parse_filing_date(filing.filed_date)
            period_ending = self.parse_filing_date(filing.period_ending)
            
            # For latest filings, period_ending might be empty, so estimate it
            if not period_ending and filing_date:
                # Estimate period ending as end of previous quarter
                # Most 10-Q filings are for quarters ending in Mar, Jun, Sep, Dec
                # Filed date is usually 1-2 months after period end
                if filing_date.month <= 3:
                    period_ending = filing_date.replace(month=12, day=31, year=filing_date.year - 1)
                elif filing_date.month <= 6:
                    period_ending = filing_date.replace(month=3, day=31)
                elif filing_date.month <= 9:
                    period_ending = filing_date.replace(month=6, day=30)
                else:
                    period_ending = filing_date.replace(month=9, day=30)
                
                logger.info(f"Estimated period ending for {filing.symbol}: {period_ending}")
            
            if not filing_date:
                logger.error(f"Invalid filing date for {filing.symbol}: {filing.filed_date}")
                return None
            
            if not period_ending:
                logger.error(f"Could not determine period ending for {filing.symbol}")
                return None
            
            # Extract fiscal year and quarter from period ending
            fiscal_year = period_ending.year
            fiscal_quarter = ((period_ending.month - 1) // 3) + 1
            
            # Insert filing record with proper duplicate handling
            # For latest filings, we don't have accession_number, so use NULL
            filing_sql = """
                INSERT INTO sec_10q_filings (
                    symbol, company_name, filing_date, period_ending, 
                    fiscal_year, fiscal_quarter, filing_url, 
                    accession_number, data_extracted, extraction_date
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                ) ON CONFLICT (symbol, period_ending, accession_number) 
                DO UPDATE SET
                    company_name = EXCLUDED.company_name,
                    filing_date = EXCLUDED.filing_date,
                    filing_url = EXCLUDED.filing_url,
                    data_extracted = EXCLUDED.data_extracted,
                    extraction_date = EXCLUDED.extraction_date
                RETURNING filing_id
            """
            
            cursor.execute(filing_sql, (
                filing.symbol,
                filing.company_name,
                filing_date,
                period_ending,
                fiscal_year,
                fiscal_quarter,
                filing.html_url,
                filing.ref_id,  # This will be our accession_number substitute
                True,
                datetime.now()
            ))
            
            result = cursor.fetchone()
            if not result:
                logger.error("No filing ID returned from database")
                return None
            filing_id = result[0]
            logger.info(f"Saved filing record with ID: {filing_id}")
            
            # Insert financial details using batch processing within same transaction
            if financial_details:
                detail_data = []
                for detail in financial_details:
                    detail_data.append((
                        filing_id,
                        detail.statement_type,
                        detail.section_name or '',
                        detail.line_item,
                        detail.line_order,
                        detail.current_amount,
                        detail.current_amount_text,
                        detail.prior_amount,
                        detail.prior_amount_text,
                        detail.units
                    ))
                
                # Remove duplicates based on the unique constraint (filing_id, statement_type, line_item)
                seen = set()
                unique_data = []
                for record in reversed(detail_data):
                    key = (record[0], record[1], record[3])  # filing_id, statement_type, line_item
                    if key not in seen:
                        seen.add(key)
                        unique_data.append(record)
                unique_data.reverse()  # Restore original order
                
                if len(unique_data) < len(detail_data):
                    logger.info(f"Removed {len(detail_data) - len(unique_data)} duplicate records from batch")
                
                # Use executemany within the same transaction for consistency
                detail_sql = """
                    INSERT INTO sec_10q_financial_details (
                        filing_id, statement_type, section_name, line_item,
                        line_item_order, current_period_amount, current_period_amount_text,
                        prior_period_amount, prior_period_amount_text, units
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
                    ) ON CONFLICT (filing_id, statement_type, line_item)
                    DO UPDATE SET
                        current_period_amount = EXCLUDED.current_period_amount,
                        current_period_amount_text = EXCLUDED.current_period_amount_text,
                        prior_period_amount = EXCLUDED.prior_period_amount,
                        prior_period_amount_text = EXCLUDED.prior_period_amount_text,
                        line_item_order = EXCLUDED.line_item_order
                """
                
                cursor.executemany(detail_sql, unique_data)
                logger.info(f"Inserted {len(unique_data)}/{len(detail_data)} financial detail records in same transaction")
            
            # Save business segments within the same transaction
            if business_segments:
                segment_sql = """
                    INSERT INTO sec_10q_business_segments (
                        filing_id, segment_name, segment_type, net_revenues,
                        operating_income, total_assets, capital_expenditures,
                        depreciation_amortization, segment_description
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s
                    ) ON CONFLICT (filing_id, segment_name, segment_type)
                    DO UPDATE SET
                        net_revenues = EXCLUDED.net_revenues,
                        operating_income = EXCLUDED.operating_income,
                        total_assets = EXCLUDED.total_assets,
                        capital_expenditures = EXCLUDED.capital_expenditures,
                        depreciation_amortization = EXCLUDED.depreciation_amortization,
                        segment_description = EXCLUDED.segment_description
                """
                
                segment_data = []
                for segment in business_segments:
                    segment_data.append((
                        filing_id,
                        segment.segment_name,
                        segment.segment_type,
                        segment.revenue,  # Maps to net_revenues
                        segment.operating_income,
                        segment.assets,  # Maps to total_assets
                        segment.capital_expenditures,
                        segment.depreciation,  # Maps to depreciation_amortization
                        segment.description
                    ))
                
                cursor.executemany(segment_sql, segment_data)
                logger.info(f"Inserted {len(segment_data)} business segment records in same transaction")
            
            # Calculate AAOIFI metrics
            try:
                cursor.execute("SELECT calculate_10q_aaoifi_ratios(%s)", (filing_id,))
                aaoifi_result = cursor.fetchone()
                if aaoifi_result and aaoifi_result[0]:
                    logger.info("AAOIFI metrics calculated successfully")
                else:
                    logger.warning("AAOIFI metrics calculation returned false")
            except Exception as e:
                logger.error(f"Error calculating AAOIFI metrics: {e}")
            
            conn.commit()
            logger.info(f"Successfully saved 10-Q data for {filing.symbol}")
            return filing_id
            
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error saving filing to database: {e}")
            return None
        finally:
            if conn:
                conn.close()
    
    def process_symbol(self, symbol: str) -> Dict[str, int]:
        """
        Process all available 10-Q filings for a symbol with performance optimization
        
        Args:
            symbol: Stock symbol to process
            
        Returns:
            Dict with processing results: {'processed': int, 'successful': int, 'failed': int}
        """
        import time
        start_time = time.time()
        
        try:
            logger.info(f"Starting 10-Q processing for {symbol}")
            
            # Step 1: Fetch filing URLs with timing
            fetch_start = time.time()
            filings = self.fetch_10q_filing_urls(symbol)
            fetch_time = time.time() - fetch_start
            
            if not filings:
                logger.warning(f"No 10-Q filings found for {symbol} (Fetch time: {fetch_time:.2f}s)")
                return {'processed': 0, 'successful': 0, 'failed': 1}
            
            logger.info(f"Found {len(filings)} 10-Q filings for {symbol} (Fetch time: {fetch_time:.2f}s)")
            
            success_count = 0
            failed_count = 0
            
            # Process each filing with performance tracking
            for filing in filings:
                filing_start = time.time()
                try:
                    # Step 2: Download and parse HTML
                    html_content = self.download_10q_html(filing)
                    
                    if not html_content:
                        logger.error(f"Failed to download HTML for {filing.symbol} - {filing.filed_date}")
                        failed_count += 1
                        continue
                    
                    # Parse financial data and business segments
                    financial_details, business_segments = self.parse_10q_html_content(html_content, filing)
                    
                    # Save to database
                    filing_id = self.save_filing_to_database(filing, financial_details, business_segments)
                    filing_time = time.time() - filing_start
                    
                    if filing_id:
                        success_count += 1
                        logger.info(f"✓ Processed filing {filing.filed_date} in {filing_time:.2f}s")
                    else:
                        failed_count += 1
                        logger.error(f"✗ Failed to save filing {filing.filed_date} in {filing_time:.2f}s")
                    
                except Exception as e:
                    filing_time = time.time() - filing_start
                    failed_count += 1
                    logger.error(f"✗ Error processing filing {filing.filed_date} in {filing_time:.2f}s: {e}")
                    continue
            
            total_time = time.time() - start_time
            logger.info(f"✓ Processed {success_count}/{len(filings)} filings for {symbol} in {total_time:.2f}s")
            
            return {
                'processed': len(filings),
                'successful': success_count,
                'failed': failed_count
            }
            
        except Exception as e:
            total_time = time.time() - start_time
            logger.error(f"✗ Error processing symbol {symbol} in {total_time:.2f}s: {e}")
            return {'processed': 0, 'successful': 0, 'failed': 1}
    
    def fetch_and_store_sec_10q(self, symbols: Optional[List[str]] = None, 
                               limit: int = 10, fetch_all: bool = False,
                               force_update: bool = False) -> Dict[str, Any]:
        """
        Main method to fetch and store SEC 10-Q data
        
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
        
        logger.info(f"Processing SEC 10-Q filings for {len(symbols_to_process)} symbols")
        
        successful = 0
        failed = 0
        symbols_processed = []
        symbol_times = []
        successful_symbols = []
        failed_symbols = []
        
        for i, symbol in enumerate(symbols_to_process, 1):
            symbol_start = time.time()
            print(f"\n[{i}/{len(symbols_to_process)}] Processing SEC 10-Q for {symbol}...")
            
            try:
                results = self.process_symbol(symbol)
                symbol_time = time.time() - symbol_start
                symbol_times.append(symbol_time)
                
                successful += results['successful']
                failed += results['failed']
                
                if results['successful'] > 0:
                    successful_symbols.append(symbol)
                    symbols_processed.append(symbol)
                    print(f"✓ Processed {results['successful']}/{results['processed']} filings for {symbol} in {symbol_time:.2f}s")
                elif results['failed'] > 0:
                    failed_symbols.append(symbol)
                    print(f"✗ Failed to process any filings for {symbol} in {symbol_time:.2f}s")
                else:
                    print(f"- No filings to process for {symbol} in {symbol_time:.2f}s")
                
                # Show progress every 5 symbols
                if i % 5 == 0 or i == len(symbols_to_process):
                    elapsed = time.time() - start_time
                    rate = (i / elapsed) * 60 if elapsed > 0 else 0  # symbols per minute
                    print(f"  Progress: {i}/{len(symbols_to_process)} symbols, {rate:.1f} symbols/min")
                
            except Exception as e:
                symbol_time = time.time() - symbol_start
                symbol_times.append(symbol_time)
                failed += 1
                failed_symbols.append(symbol)
                print(f"✗ Error processing {symbol} in {symbol_time:.2f}s: {e}")
        
        processing_time = time.time() - start_time
        avg_time_per_symbol = sum(symbol_times) / len(symbol_times) if symbol_times else 0
        
        # Performance Summary
        print(f"\n{'='*50}")
        print(f"SEC 10-Q PROCESSING COMPLETED")
        print(f"{'='*50}")
        print(f"Total symbols processed: {len(symbols_to_process)}")
        print(f"Symbols with filings: {len(successful_symbols)}")
        print(f"Symbols with errors: {len(failed_symbols)}")
        print(f"")
        print(f"PERFORMANCE METRICS:")
        print(f"Total execution time: {processing_time:.2f}s")
        print(f"Average time per symbol: {avg_time_per_symbol:.2f}s")
        if successful > 0:
            filings_per_second = successful / processing_time
            print(f"Processing rate: {filings_per_second:.2f} filings/second")
        
        if successful_symbols:
            print(f"\nSuccessful symbols: {', '.join(successful_symbols[:10])}")
            if len(successful_symbols) > 10:
                print(f"  ... and {len(successful_symbols) - 10} more")
        
        if failed_symbols:
            print(f"\nFailed symbols: {', '.join(failed_symbols[:10])}")
            if len(failed_symbols) > 10:
                print(f"  ... and {len(failed_symbols) - 10} more")
        
        processing_time = time.time() - start_time
        
        results = {
            'successful': successful,
            'failed': failed,
            'total': len(symbols_to_process),
            'symbols_processed': symbols_processed,
            'processing_time': processing_time
        }
        
        logger.info(f"SEC 10-Q processing completed: {successful} successful, {failed} failed")
        
        # Clean up resources
        try:
            self.close_session()
        except Exception as e:
            logger.warning(f"Error closing session: {e}")
        
        return results
    
    def get_sec_10q_summary(self) -> Optional[Dict[str, Any]]:
        """
        Get summary statistics for SEC 10-Q data in database
        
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
                    COUNT(DISTINCT f.symbol) as symbols_with_10q_filings,
                    COUNT(*) as total_10q_filings,
                    COUNT(DISTINCT f.fiscal_year) as unique_fiscal_years,
                    MIN(f.filing_date) as earliest_filing,
                    MAX(f.filing_date) as latest_filing,
                    COUNT(CASE WHEN f.data_extracted = true THEN 1 END) as filings_with_data,
                    COUNT(DISTINCT fd.statement_type) as unique_statement_types,
                    COUNT(fd.detail_id) as total_financial_details,
                    COUNT(DISTINCT fd.line_item) as unique_line_items,
                    COUNT(DISTINCT bs.segment_name) as unique_business_segments,
                    COUNT(am.metrics_id) as filings_with_aaoifi_metrics,
                    COUNT(CASE WHEN am.overall_aaoifi_compliant = true THEN 1 END) as aaoifi_compliant_filings
                FROM sec_10q_filings f
                LEFT JOIN sec_10q_financial_details fd ON f.filing_id = fd.filing_id
                LEFT JOIN sec_10q_business_segments bs ON f.filing_id = bs.filing_id
                LEFT JOIN sec_10q_aaoifi_metrics am ON f.filing_id = am.filing_id
            """)
            
            result = cursor.fetchone()
            if not result:
                return None
            summary = dict(result)
            
            # Get statement type breakdown
            cursor.execute("""
                SELECT 
                    fd.statement_type,
                    COUNT(DISTINCT f.symbol) as symbols_count,
                    COUNT(*) as line_items_count
                FROM sec_10q_filings f
                JOIN sec_10q_financial_details fd ON f.filing_id = fd.filing_id
                GROUP BY fd.statement_type
                ORDER BY symbols_count DESC
            """)
            
            statement_breakdown = {row['statement_type']: dict(row) for row in cursor.fetchall()}
            summary['statement_breakdown'] = statement_breakdown
            
            return summary
            
        except Exception as e:
            logger.error(f"Error getting SEC 10-Q summary: {e}")
            return None
        finally:
            if conn:
                conn.close()
