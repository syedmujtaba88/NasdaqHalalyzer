"""
Simple NASDAQ API client for NasdaqHalalyzer
"""

import requests
from typing import Optional, Dict, Any
import time
import urllib.parse
from .config import config


class NasdaqAPI:
    """Simple NASDAQ API client."""
    
    def __init__(self):
        self.base_url = config.nasdaq_api_base_url
        self.timeout = config.nasdaq_api_timeout
        self.session = requests.Session()
        
        # Set common headers
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'application/json, text/plain, */*',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
        })
    
    def encode_symbol(self, symbol: str) -> str:
        """
        Properly encode stock symbols for NASDAQ API URLs.
        Handles special characters like '/' in symbols like 'HEI/A'.
        """
        # URL encode the symbol - forward slashes become %2F
        return urllib.parse.quote(symbol, safe='')
    
    def make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        """Make a request to NASDAQ API."""
        url = f"{self.base_url}/{endpoint.lstrip('/')}"
        
        try:
            print(f"Making request to: {url}")
            if params:
                print(f"Parameters: {params}")
                
            response = self.session.get(url, params=params, timeout=self.timeout)
            response.raise_for_status()
            
            data = response.json()
            print(f"Response received successfully (status: {response.status_code})")
            return data
            
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return None
        except ValueError as e:
            print(f"JSON decode failed: {e}")
            return None
    
    def get_stock_listing(self, market: str = "nasdaq") -> Optional[Dict[str, Any]]:
        """Get stock listing data."""
        endpoint = f"screener/stocks"
        params = {
            "tableonly": "true",
            "limit": 25,
            "offset": 0,
            "exchange": market
        }
        return self.make_request(endpoint, params)
    
    def get_stock_info(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get stock information for a specific symbol."""
        encoded_symbol = self.encode_symbol(symbol)
        endpoint = f"quote/{encoded_symbol}/info"
        params = {"assetclass": "stocks"}
        return self.make_request(endpoint, params)
    
    def get_stock_summary(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get stock summary for a specific symbol."""
        encoded_symbol = self.encode_symbol(symbol)
        endpoint = f"quote/{encoded_symbol}/summary"
        params = {"assetclass": "stocks"}
        return self.make_request(endpoint, params)
    
    def get_dividends(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get dividend data for a specific symbol."""
        encoded_symbol = self.encode_symbol(symbol)
        endpoint = f"quote/{encoded_symbol}/dividends"
        params = {"assetclass": "stocks"}
        return self.make_request(endpoint, params)
    
    def get_historical_data(self, symbol: str, from_date: str, to_date: str) -> Optional[Dict[str, Any]]:
        """Get historical price data for a specific symbol."""
        encoded_symbol = self.encode_symbol(symbol)
        endpoint = f"quote/{encoded_symbol}/historical"
        params = {
            "assetclass": "stocks",
            "fromdate": from_date,
            "limit": 9999,
            "todate": to_date,
            "random": 10
        }
        return self.make_request(endpoint, params)
    
    def get_financials(self, symbol: str, frequency: int = 1) -> Optional[Dict[str, Any]]:
        """
        Get financial data for a specific symbol.
        
        Args:
            symbol: Stock symbol
            frequency: 1 for annual, 2 for quarterly
        """
        encoded_symbol = self.encode_symbol(symbol)
        endpoint = f"company/{encoded_symbol}/financials"
        params = {"frequency": frequency}
        return self.make_request(endpoint, params)
    
    def close(self):
        """Close the session."""
        self.session.close()
