#!/usr/bin/env python3
"""
NASDAQ Halalyzer - Main Command Line Interface

A comprehensive tool for fetching and analyzing NASDAQ stock data.
Provides options to fetch basic stock listings or enhance them with detailed summary data.
"""

import sys
import os
import argparse
from typing import List, Optional

# Add src directory to Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from nasdaqhalalyzer.stock_fetcher import StockDataProcessor
from nasdaqhalalyzer.stock_summary_fetcher import StockSummaryProcessor
from nasdaqhalalyzer.financial_fetcher import FinancialDataProcessor
from nasdaqhalalyzer.historical_fetcher import HistoricalDataProcessor
from nasdaqhalalyzer.dividend_fetcher import DividendDataProcessor
from nasdaqhalalyzer.sec_10q_processor import SEC10QProcessor
from nasdaqhalalyzer.zoya_scraper import ZoyaScraper


def fetch_stocks(limit: int = 100, offset: int = 0, fetch_all: bool = False) -> None:
    """Fetch basic stock listing data from NASDAQ API."""
    print("NASDAQ Stock Data Fetcher")
    print("=" * 50)
    
    processor = StockDataProcessor()
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        limit = 10000  # High limit to get all stocks
        print("Fetching ALL available stock data...")
    else:
        print(f"Fetching stock data (limit={limit}, offset={offset})...")
    
    # Fetch stock data
    results = processor.fetch_and_store_stocks(limit=limit, offset=offset, fetch_all=fetch_all)
    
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


def enhance_stocks(symbols: Optional[List[str]] = None, limit: int = 100, fetch_all: bool = False) -> None:
    """Enhance existing stock records with detailed summary data."""
    print("NASDAQ Stock Summary Enhancement")
    print("=" * 50)
    
    processor = StockSummaryProcessor()
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        # Set a very high limit to get all stocks
        limit = 10000  # Should be more than any reasonable number of stocks
        print("Fetching summary data for ALL stocks without summary data...")
    elif symbols:
        print(f"Fetching summary data for specific symbols: {symbols}")
    else:
        print(f"Fetching summary data for up to {limit} stocks...")
    
    # Enhance stocks with summary data
    results = processor.fetch_and_enhance_stocks(symbols=symbols, limit=limit, fetch_all=fetch_all)
    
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


def fetch_financials(symbols: Optional[List[str]] = None, limit: int = 10, 
                    frequencies: List[str] = ['annual', 'quarterly'], fetch_all: bool = False,
                    force_update: bool = False) -> None:
    """Fetch financial data (income statement, balance sheet, cash flow, ratios) for stocks."""
    print("NASDAQ Financial Data Fetcher")
    print("=" * 50)
    
    processor = FinancialDataProcessor()
    
    # Convert frequency strings to API frequency codes
    frequency_codes = []
    for freq in frequencies:
        if freq.lower() == 'annual':
            frequency_codes.append(1)
        elif freq.lower() == 'quarterly':
            frequency_codes.append(2)
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        limit = 1000  # High limit for all stocks
        if force_update:
            print("Fetching financial data for ALL stocks (forcing updates for recent data)...")
        else:
            print("Fetching financial data for ALL stocks without recent financial data...")
    elif symbols:
        print(f"Fetching financial data for specific symbols: {symbols}")
    else:
        print(f"Fetching financial data for up to {limit} stocks...")
    
    # Fetch financial data
    results = processor.fetch_and_store_financials(
        symbols=symbols, 
        frequencies=frequency_codes, 
        limit=limit,
        fetch_all=fetch_all,
        force_update=force_update
    )
    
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


def fetch_historical(symbols: Optional[List[str]] = None, limit: int = 10, 
                    from_date: Optional[str] = None, to_date: Optional[str] = None, 
                    fetch_all: bool = False) -> None:
    """Fetch historical price data (OHLCV) for stocks."""
    print("NASDAQ Historical Data Fetcher")
    print("=" * 50)
    
    processor = HistoricalDataProcessor()
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        limit = 1000  # High limit for all stocks
        print("Fetching historical data for ALL stocks without recent historical data...")
    elif symbols:
        print(f"Fetching historical data for specific symbols: {symbols}")
    else:
        print(f"Fetching historical data for up to {limit} stocks...")
    
    # Show date range
    if from_date and to_date:
        print(f"Date range: {from_date} to {to_date}")
    elif from_date:
        print(f"From date: {from_date} (to current)")
    elif to_date:
        print(f"To date: {to_date} (from 1 year ago)")
    else:
        print("Date range: Last 1 year")
    
    # Fetch historical data
    results = processor.fetch_and_store_historical(
        symbols=symbols, 
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        fetch_all=fetch_all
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


def fetch_dividends(symbols: Optional[List[str]] = None, limit: int = 10, 
                   fetch_all: bool = False, force_update: bool = False) -> None:
    """Fetch dividend data (historical dividend payments) for stocks."""
    print("NASDAQ Dividend Data Fetcher")
    print("=" * 50)
    
    processor = DividendDataProcessor()
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        limit = 1000  # High limit for all stocks
        if force_update:
            print("Fetching dividend data for ALL stocks (forcing updates for recent data)...")
        else:
            print("Fetching dividend data for ALL stocks without recent dividend data...")
    elif symbols:
        print(f"Fetching dividend data for specific symbols: {symbols}")
    else:
        print(f"Fetching dividend data for up to {limit} stocks...")
    
    # Fetch dividend data
    results = processor.fetch_and_store_dividends(
        symbols=symbols, 
        limit=limit,
        fetch_all=fetch_all,
        force_update=force_update
    )
    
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
            
            if summary.get('earliest_dividend') and summary.get('latest_dividend'):
                print(f"Date range: {summary['earliest_dividend']} to {summary['latest_dividend']}")
                
            if summary.get('avg_dividend_amount'):
                print(f"Average dividend amount: ${summary['avg_dividend_amount']:.4f}")
                
            if summary.get('total_dividend_amount'):
                print(f"Total dividend amount: ${summary['total_dividend_amount']:.2f}")
                
            print(f"Currencies used: {summary.get('currencies_used', 0)}")


def fetch_sec_10q(symbols: Optional[List[str]] = None, limit: int = 10, 
                  fetch_all: bool = False, force_update: bool = False) -> None:
    """Fetch SEC 10-Q quarterly filing data for stocks."""
    print("NASDAQ SEC 10-Q Filing Data Fetcher")
    print("=" * 50)
    
    processor = SEC10QProcessor()
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        limit = 1000  # High limit for all stocks
        if force_update:
            print("Fetching SEC 10-Q data for ALL stocks (forcing updates for recent data)...")
        else:
            print("Fetching SEC 10-Q data for ALL stocks without recent 10-Q data...")
    elif symbols:
        print(f"Fetching SEC 10-Q data for specific symbols: {symbols}")
    else:
        print(f"Fetching SEC 10-Q data for up to {limit} stocks...")
    
    # Fetch SEC 10-Q data
    results = processor.fetch_and_store_sec_10q(
        symbols=symbols, 
        limit=limit,
        fetch_all=fetch_all,
        force_update=force_update
    )
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("SEC 10-Q DATA SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = processor.get_sec_10q_summary()
        if summary:
            print(f"Symbols with 10-Q filings: {summary.get('symbols_with_10q_filings', 0)}")
            print(f"Total 10-Q filings: {summary.get('total_10q_filings', 0)}")
            print(f"Filings with extracted data: {summary.get('filings_with_data', 0)}")
            
            if summary.get('earliest_filing') and summary.get('latest_filing'):
                print(f"Filing date range: {summary['earliest_filing']} to {summary['latest_filing']}")
            
            print(f"Unique fiscal years: {summary.get('unique_fiscal_years', 0)}")
            print(f"Unique statement types: {summary.get('unique_statement_types', 0)}")
            print(f"Total financial details: {summary.get('total_financial_details', 0)}")
            print(f"Unique line items: {summary.get('unique_line_items', 0)}")
            print(f"Unique business segments: {summary.get('unique_business_segments', 0)}")
            print(f"Filings with AAOIFI metrics: {summary.get('filings_with_aaoifi_metrics', 0)}")
            print(f"AAOIFI compliant filings: {summary.get('aaoifi_compliant_filings', 0)}")
            
            # Show statement type breakdown if available
            if summary.get('statement_breakdown'):
                print(f"\nSTATEMENT TYPE BREAKDOWN:")
                for stmt_type, details in summary['statement_breakdown'].items():
                    print(f"  {stmt_type}: {details['symbols_count']} symbols, {details['line_items_count']} line items")


def fetch_zoya(symbols: Optional[List[str]] = None, limit: int = 10, 
               fetch_all: bool = False, force_update: bool = False) -> None:
    """Fetch Zoya Finance Islamic compliance data for stocks."""
    print("Zoya Finance Islamic Compliance Data Scraper")
    print("=" * 50)
    
    scraper = ZoyaScraper()
    
    # Determine the limit based on fetch_all option
    if fetch_all:
        limit = 1000  # High limit for all stocks
        if force_update:
            print("Fetching Zoya compliance data for ALL stocks (forcing updates for recent data)...")
        else:
            print("Fetching Zoya compliance data for ALL stocks without recent compliance data...")
    elif symbols:
        print(f"Fetching Zoya compliance data for specific symbols: {symbols}")
    else:
        print(f"Fetching Zoya compliance data for up to {limit} stocks...")
    
    # Fetch Zoya compliance data
    results = scraper.fetch_and_store_zoya_compliance(
        symbols=symbols, 
        limit=limit,
        fetch_all=fetch_all,
        force_update=force_update
    )
    
    if results['successful'] > 0:
        print("\n" + "=" * 50)
        print("ZOYA COMPLIANCE DATA SUMMARY")
        print("=" * 50)
        
        # Get and display summary
        summary = scraper.get_zoya_compliance_summary()
        if summary:
            print(f"Total symbols checked: {summary.get('total_symbols_checked', 0)}")
            print(f"Found on Zoya: {summary.get('found_on_zoya', 0)}")
            print(f"Not found on Zoya: {summary.get('not_found_on_zoya', 0)}")
            print(f"Symbols with status: {summary.get('symbols_with_status', 0)}")
            print(f"Compliant: {summary.get('compliant_count', 0)}")
            print(f"Non-compliant: {summary.get('non_compliant_count', 0)}")
            print(f"Symbols with errors: {summary.get('symbols_with_errors', 0)}")
            
            if summary.get('earliest_scrape') and summary.get('latest_scrape'):
                print(f"Scrape date range: {summary['earliest_scrape']} to {summary['latest_scrape']}")
            
            # Show status breakdown if available
            if summary.get('status_breakdown'):
                print(f"\nCOMPLIANCE STATUS BREAKDOWN:")
                for status, count in summary['status_breakdown'].items():
                    print(f"  {status}: {count}")


def get_database_status() -> None:
    """Display current database status and statistics."""
    print("NASDAQ Halalyzer - Database Status")
    print("=" * 50)
    
    # Get basic stock data summary
    stock_processor = StockDataProcessor()
    stock_summary = stock_processor.get_stock_summary()
    
    if stock_summary:
        print("BASIC STOCK DATA:")
        print(f"  Total stocks: {stock_summary.get('total_stocks', 0)}")
        print(f"  With prices: {stock_summary.get('stocks_with_price', 0)}")
        print(f"  With market cap: {stock_summary.get('stocks_with_market_cap', 0)}")
        print(f"  Unique sectors: {stock_summary.get('unique_sectors', 0)}")
        print(f"  Unique countries: {stock_summary.get('unique_countries', 0)}")
        
        if stock_summary.get('earliest_ipo') and stock_summary.get('latest_ipo'):
            print(f"  IPO year range: {stock_summary['earliest_ipo']} - {stock_summary['latest_ipo']}")
    
    # Get enhancement summary
    enhancement_processor = StockSummaryProcessor()
    enhancement_summary = enhancement_processor.get_enhancement_summary()
    
    if enhancement_summary:
        print(f"\nENHANCEMENT DATA:")
        print(f"  With exchange data: {enhancement_summary.get('stocks_with_exchange', 0)}")
        print(f"  With price targets: {enhancement_summary.get('stocks_with_target', 0)}")
        print(f"  With volume data: {enhancement_summary.get('stocks_with_volume', 0)}")
        print(f"  With 52-week data: {enhancement_summary.get('stocks_with_52week', 0)}")
        print(f"  With dividend data: {enhancement_summary.get('stocks_with_dividend', 0)}")
        print(f"  Unique exchanges: {enhancement_summary.get('unique_exchanges', 0)}")
        
        # Calculate completion percentage
        total = enhancement_summary.get('total_stocks', 0)
        enhanced = enhancement_summary.get('stocks_with_exchange', 0)
        if total > 0:
            percentage = (enhanced / total) * 100
            print(f"  Enhancement completion: {enhanced}/{total} ({percentage:.1f}%)")
    
    # Get financial data summary
    financial_processor = FinancialDataProcessor()
    financial_summary = financial_processor.get_financial_summary()
    
    if financial_summary:
        print(f"\nFINANCIAL DATA:")
        print(f"  Symbols with financials: {financial_summary.get('symbols_with_financials', 0)}")
        print(f"  With income statements: {financial_summary.get('symbols_with_income', 0)}")
        print(f"  With balance sheets: {financial_summary.get('symbols_with_balance', 0)}")
        print(f"  With cash flow: {financial_summary.get('symbols_with_cashflow', 0)}")
        print(f"  With financial ratios: {financial_summary.get('symbols_with_ratios', 0)}")
        print(f"  With annual data: {financial_summary.get('symbols_with_annual', 0)}")
        print(f"  With quarterly data: {financial_summary.get('symbols_with_quarterly', 0)}")
        print(f"  Total financial records: {financial_summary.get('total_financial_records', 0)}")
        print(f"  Unique periods: {financial_summary.get('unique_periods', 0)}")
        print(f"  Unique line items: {financial_summary.get('unique_line_items', 0)}")
    
    # Get historical data summary
    historical_processor = HistoricalDataProcessor()
    historical_summary = historical_processor.get_historical_summary()
    
    if historical_summary:
        print(f"\nHISTORICAL PRICE DATA:")
        print(f"  Symbols with history: {historical_summary.get('symbols_with_history', 0)}")
        print(f"  Total price records: {historical_summary.get('total_price_records', 0)}")
        print(f"  Records with open: {historical_summary.get('records_with_open', 0)}")
        print(f"  Records with high: {historical_summary.get('records_with_high', 0)}")
        print(f"  Records with low: {historical_summary.get('records_with_low', 0)}")
        print(f"  Records with close: {historical_summary.get('records_with_close', 0)}")
        print(f"  Records with volume: {historical_summary.get('records_with_volume', 0)}")
        
        if historical_summary.get('earliest_date') and historical_summary.get('latest_date'):
            print(f"  Date range: {historical_summary['earliest_date']} to {historical_summary['latest_date']}")
            
        if historical_summary.get('avg_close_price'):
            print(f"  Average close price: ${historical_summary['avg_close_price']:.2f}")
            
        if historical_summary.get('avg_volume'):
            print(f"  Average volume: {historical_summary['avg_volume']:,.0f}")
    
    # Get dividend data summary
    dividend_processor = DividendDataProcessor()
    dividend_summary = dividend_processor.get_dividend_summary()
    
    if dividend_summary:
        print(f"\nDIVIDEND DATA:")
        print(f"  Symbols with dividends: {dividend_summary.get('symbols_with_dividends', 0)}")
        print(f"  Total dividend records: {dividend_summary.get('total_dividend_records', 0)}")
        print(f"  Unique ex-dividend dates: {dividend_summary.get('unique_ex_dates', 0)}")
        print(f"  Dividend types: {dividend_summary.get('unique_dividend_types', 0)}")
        
        if dividend_summary.get('earliest_dividend') and dividend_summary.get('latest_dividend'):
            print(f"  Date range: {dividend_summary['earliest_dividend']} to {dividend_summary['latest_dividend']}")
            
        if dividend_summary.get('avg_dividend_amount'):
            print(f"  Average dividend amount: ${dividend_summary['avg_dividend_amount']:.4f}")
            
        if dividend_summary.get('total_dividend_amount'):
            print(f"  Total dividend amount: ${dividend_summary['total_dividend_amount']:.2f}")
            
        print(f"  Currencies used: {dividend_summary.get('currencies_used', 0)}")
    
    # Get SEC 10-Q data summary
    try:
        sec_processor = SEC10QProcessor()
        sec_summary = sec_processor.get_sec_10q_summary()
        
        if sec_summary:
            print(f"\nSEC 10-Q FILING DATA:")
            print(f"  Symbols with 10-Q filings: {sec_summary.get('symbols_with_10q_filings', 0)}")
            print(f"  Total 10-Q filings: {sec_summary.get('total_10q_filings', 0)}")
            print(f"  Filings with extracted data: {sec_summary.get('filings_with_data', 0)}")
            print(f"  Unique fiscal years: {sec_summary.get('unique_fiscal_years', 0)}")
            print(f"  Unique statement types: {sec_summary.get('unique_statement_types', 0)}")
            print(f"  Total financial details: {sec_summary.get('total_financial_details', 0)}")
            print(f"  Unique line items: {sec_summary.get('unique_line_items', 0)}")
            print(f"  Unique business segments: {sec_summary.get('unique_business_segments', 0)}")
            print(f"  Filings with AAOIFI metrics: {sec_summary.get('filings_with_aaoifi_metrics', 0)}")
            print(f"  AAOIFI compliant filings: {sec_summary.get('aaoifi_compliant_filings', 0)}")
            
            if sec_summary.get('earliest_filing') and sec_summary.get('latest_filing'):
                print(f"  Filing date range: {sec_summary['earliest_filing']} to {sec_summary['latest_filing']}")
    
    except Exception as e:
        print(f"\nSEC 10-Q FILING DATA: Error accessing data - {e}")
    
    # Get Zoya compliance data summary
    try:
        zoya_scraper = ZoyaScraper()
        zoya_summary = zoya_scraper.get_zoya_compliance_summary()
        
        if zoya_summary:
            print(f"\nZOYA COMPLIANCE DATA:")
            print(f"  Total symbols checked: {zoya_summary.get('total_symbols_checked', 0)}")
            print(f"  Found on Zoya: {zoya_summary.get('found_on_zoya', 0)}")
            print(f"  Not found on Zoya: {zoya_summary.get('not_found_on_zoya', 0)}")
            print(f"  Symbols with status: {zoya_summary.get('symbols_with_status', 0)}")
            print(f"  Compliant: {zoya_summary.get('compliant_count', 0)}")
            print(f"  Non-compliant: {zoya_summary.get('non_compliant_count', 0)}")
            print(f"  Symbols with errors: {zoya_summary.get('symbols_with_errors', 0)}")
            
            if zoya_summary.get('earliest_scrape') and zoya_summary.get('latest_scrape'):
                print(f"  Scrape date range: {zoya_summary['earliest_scrape']} to {zoya_summary['latest_scrape']}")
    
    except Exception as e:
        print(f"\nZOYA COMPLIANCE DATA: Error accessing data - {e}")


def main():
    """Main command line interface."""
    parser = argparse.ArgumentParser(
        description='NASDAQ Halalyzer - Fetch and analyze NASDAQ stock data',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s fetch                           # Fetch basic stock data (default 100 stocks)
  %(prog)s fetch --all                     # Fetch ALL available stock data
  %(prog)s fetch --limit 500               # Fetch 500 stocks
  %(prog)s fetch --limit 1000 --offset 500 # Fetch 1000 stocks starting from offset 500
  
  %(prog)s enhance                         # Enhance 100 stocks with summary data
  %(prog)s enhance --all                   # Enhance ALL stocks with summary data
  %(prog)s enhance --limit 200             # Enhance up to 200 stocks
  %(prog)s enhance --symbols AAPL NVDA     # Enhance specific symbols only
  %(prog)s enhance --symbols MSFT,GOOGL    # Enhance specific symbols (comma-separated)
  
  %(prog)s financials                      # Fetch financial data for 10 stocks  
  %(prog)s financials --all                # Fetch financial data for ALL stocks
  %(prog)s financials --limit 50           # Fetch financial data for up to 50 stocks
  %(prog)s financials --symbols AAPL NVDA  # Fetch financial data for specific symbols
  %(prog)s financials --annual-only        # Fetch only annual financial data
  %(prog)s financials --quarterly-only     # Fetch only quarterly financial data
  
  %(prog)s historical                      # Fetch historical price data for 10 stocks (last 1 year)
  %(prog)s historical --all                # Fetch historical data for ALL stocks  
  %(prog)s historical --limit 50           # Fetch historical data for up to 50 stocks
  %(prog)s historical --symbols AAPL NVDA  # Fetch historical data for specific symbols
  %(prog)s historical --from-date 2024-01-01 # Fetch from specific start date
  %(prog)s historical --to-date 2024-12-31   # Fetch to specific end date
  %(prog)s historical --from-date 2024-06-01 --to-date 2024-07-01 # Specific date range
  
  %(prog)s dividends                       # Fetch dividend data for 10 stocks  
  %(prog)s dividends --all                 # Fetch dividend data for ALL stocks
  %(prog)s dividends --limit 50            # Fetch dividend data for up to 50 stocks
  %(prog)s dividends --symbols AAPL NVDA   # Fetch dividend data for specific symbols
  %(prog)s dividends --force-update        # Force update even if data was updated recently
  
  %(prog)s sec10q                          # Fetch SEC 10-Q filing data for 10 stocks  
  %(prog)s sec10q --all                    # Fetch SEC 10-Q data for ALL stocks
  %(prog)s sec10q --limit 20               # Fetch SEC 10-Q data for up to 20 stocks
  %(prog)s sec10q --symbols AAPL NVDA      # Fetch SEC 10-Q data for specific symbols
  %(prog)s sec10q --force-update           # Force update even if data was updated recently
  
  %(prog)s zoya                            # Fetch Zoya Finance compliance data for 10 stocks  
  %(prog)s zoya --all                      # Fetch Zoya compliance data for ALL stocks
  %(prog)s zoya --limit 50                 # Fetch Zoya compliance data for up to 50 stocks
  %(prog)s zoya --symbols AAPL NVDA        # Fetch Zoya compliance data for specific symbols
  %(prog)s zoya --force-update             # Force update even if data was updated recently
  
  %(prog)s status                          # Show database status and statistics
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Fetch command
    fetch_parser = subparsers.add_parser('fetch', help='Fetch basic stock listing data')
    fetch_group = fetch_parser.add_mutually_exclusive_group()
    fetch_group.add_argument('--all', action='store_true',
                            help='Fetch ALL available stock data')
    fetch_group.add_argument('--limit', type=int, default=100,
                            help='Number of stocks to fetch (default: 100)')
    fetch_parser.add_argument('--offset', type=int, default=0,
                             help='Starting offset for pagination (default: 0)')
    
    # Enhance command  
    enhance_parser = subparsers.add_parser('enhance', help='Enhance stocks with summary data')
    enhance_group = enhance_parser.add_mutually_exclusive_group()
    enhance_group.add_argument('--all', action='store_true',
                              help='Enhance ALL stocks that need summary data')
    enhance_group.add_argument('--limit', type=int, default=100,
                              help='Maximum number of stocks to enhance (default: 100)')
    enhance_parser.add_argument('--symbols', type=str, nargs='*',
                               help='Specific stock symbols to enhance (space or comma separated)')
    
    # Financials command
    financials_parser = subparsers.add_parser('financials', help='Fetch financial data (income, balance, cash flow, ratios)')
    financials_group = financials_parser.add_mutually_exclusive_group()
    financials_group.add_argument('--all', action='store_true',
                                 help='Fetch financial data for ALL stocks without financial data')
    financials_group.add_argument('--limit', type=int, default=10,
                                 help='Maximum number of stocks to process (default: 10)')
    financials_parser.add_argument('--symbols', type=str, nargs='*',
                                  help='Specific stock symbols to fetch financials for (space or comma separated)')
    
    # Frequency options for financials
    freq_group = financials_parser.add_mutually_exclusive_group()
    freq_group.add_argument('--annual-only', action='store_true',
                           help='Fetch only annual financial data')
    freq_group.add_argument('--quarterly-only', action='store_true', 
                           help='Fetch only quarterly financial data')
    
    # Force update option for financials
    financials_parser.add_argument('--force-update', action='store_true',
                                  help='Force update even if data was updated within last 3 months')
    
    # Historical command
    historical_parser = subparsers.add_parser('historical', help='Fetch historical price data (OHLCV)')
    historical_group = historical_parser.add_mutually_exclusive_group()
    historical_group.add_argument('--all', action='store_true',
                                 help='Fetch historical data for ALL stocks without recent historical data')
    historical_group.add_argument('--limit', type=int, default=10,
                                 help='Maximum number of stocks to process (default: 10)')
    historical_parser.add_argument('--symbols', type=str, nargs='*',
                                  help='Specific stock symbols to fetch historical data for (space or comma separated)')
    historical_parser.add_argument('--from-date', type=str,
                                  help='Start date for historical data (YYYY-MM-DD format)')
    historical_parser.add_argument('--to-date', type=str,
                                  help='End date for historical data (YYYY-MM-DD format)')
    
    # Dividends command
    dividends_parser = subparsers.add_parser('dividends', help='Fetch dividend data (historical dividend payments)')
    dividends_group = dividends_parser.add_mutually_exclusive_group()
    dividends_group.add_argument('--all', action='store_true',
                                help='Fetch dividend data for ALL stocks without dividend data')
    dividends_group.add_argument('--limit', type=int, default=10,
                                help='Maximum number of stocks to process (default: 10)')
    dividends_parser.add_argument('--symbols', type=str, nargs='*',
                                 help='Specific stock symbols to fetch dividend data for (space or comma separated)')
    dividends_parser.add_argument('--force-update', action='store_true',
                                 help='Force update even if data was updated recently')
    
    # SEC 10-Q command
    sec10q_parser = subparsers.add_parser('sec10q', help='Fetch SEC 10-Q quarterly filing data')
    sec10q_group = sec10q_parser.add_mutually_exclusive_group()
    sec10q_group.add_argument('--all', action='store_true',
                             help='Fetch SEC 10-Q data for ALL stocks without recent 10-Q data')
    sec10q_group.add_argument('--limit', type=int, default=10,
                             help='Maximum number of stocks to process (default: 10)')
    sec10q_parser.add_argument('--symbols', type=str, nargs='*',
                              help='Specific stock symbols to fetch SEC 10-Q data for (space or comma separated)')
    sec10q_parser.add_argument('--force-update', action='store_true',
                              help='Force update even if data was updated recently')
    
    # Zoya command
    zoya_parser = subparsers.add_parser('zoya', help='Fetch Zoya Finance Islamic compliance data')
    zoya_group = zoya_parser.add_mutually_exclusive_group()
    zoya_group.add_argument('--all', action='store_true',
                           help='Fetch Zoya compliance data for ALL stocks without recent compliance data')
    zoya_group.add_argument('--limit', type=int, default=10,
                           help='Maximum number of stocks to process (default: 10)')
    zoya_parser.add_argument('--symbols', type=str, nargs='*',
                            help='Specific stock symbols to fetch Zoya compliance data for (space or comma separated)')
    zoya_parser.add_argument('--force-update', action='store_true',
                            help='Force update even if data was updated recently')
    
    # Status command
    status_parser = subparsers.add_parser('status', help='Show database status and statistics')
    
    # Parse arguments
    args = parser.parse_args()
    
    # Handle no command provided
    if not args.command:
        parser.print_help()
        return
    
    try:
        if args.command == 'fetch':
            fetch_stocks(limit=args.limit, offset=args.offset, fetch_all=args.all)
            
        elif args.command == 'enhance':
            # Parse symbols if provided
            symbols = None
            if args.symbols:
                # Handle both space-separated and comma-separated symbols
                symbols = []
                for symbol_arg in args.symbols:
                    # Split by comma in case user provided comma-separated list
                    symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
                # Remove empty strings
                symbols = [s for s in symbols if s]
            
            enhance_stocks(symbols=symbols, limit=args.limit, fetch_all=args.all)
            
        elif args.command == 'financials':
            # Parse symbols if provided
            symbols = None
            if args.symbols:
                # Handle both space-separated and comma-separated symbols
                symbols = []
                for symbol_arg in args.symbols:
                    # Split by comma in case user provided comma-separated list
                    symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
                # Remove empty strings
                symbols = [s for s in symbols if s]
            
            # Determine frequencies to fetch
            frequencies = ['annual', 'quarterly']  # Default to both
            if args.annual_only:
                frequencies = ['annual']
            elif args.quarterly_only:
                frequencies = ['quarterly']
            
            fetch_financials(symbols=symbols, limit=args.limit, 
                           frequencies=frequencies, fetch_all=args.all,
                           force_update=args.force_update)
            
        elif args.command == 'historical':
            # Parse symbols if provided
            symbols = None
            if args.symbols:
                # Handle both space-separated and comma-separated symbols
                symbols = []
                for symbol_arg in args.symbols:
                    # Split by comma in case user provided comma-separated list
                    symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
                # Remove empty strings
                symbols = [s for s in symbols if s]
            
            fetch_historical(symbols=symbols, limit=args.limit, 
                           from_date=getattr(args, 'from_date', None),
                           to_date=getattr(args, 'to_date', None),
                           fetch_all=args.all)
            
        elif args.command == 'dividends':
            # Parse symbols if provided
            symbols = None
            if args.symbols:
                # Handle both space-separated and comma-separated symbols
                symbols = []
                for symbol_arg in args.symbols:
                    # Split by comma in case user provided comma-separated list
                    symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
                # Remove empty strings
                symbols = [s for s in symbols if s]
            
            fetch_dividends(symbols=symbols, limit=args.limit, 
                          fetch_all=args.all, force_update=args.force_update)
            
        elif args.command == 'sec10q':
            # Parse symbols if provided
            symbols = None
            if args.symbols:
                # Handle both space-separated and comma-separated symbols
                symbols = []
                for symbol_arg in args.symbols:
                    # Split by comma in case user provided comma-separated list
                    symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
                # Remove empty strings
                symbols = [s for s in symbols if s]
            
            fetch_sec_10q(symbols=symbols, limit=args.limit, 
                         fetch_all=args.all, force_update=args.force_update)
            
        elif args.command == 'zoya':
            # Parse symbols if provided
            symbols = None
            if args.symbols:
                # Handle both space-separated and comma-separated symbols
                symbols = []
                for symbol_arg in args.symbols:
                    # Split by comma in case user provided comma-separated list
                    symbols.extend([s.strip().upper() for s in symbol_arg.split(',')])
                # Remove empty strings
                symbols = [s for s in symbols if s]
            
            fetch_zoya(symbols=symbols, limit=args.limit, 
                      fetch_all=args.all, force_update=args.force_update)
            
        elif args.command == 'status':
            get_database_status()
            
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\nError: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
