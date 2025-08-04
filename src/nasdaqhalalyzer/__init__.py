"""
NasdaqHalalyzer - NASDAQ Stock Analysis Platform

A minimal Python package for analyzing NASDAQ stock data including:
- Stock listings and company information
- Financial statements data
- Database storage using PostgreSQL

Author: NasdaqHalalyzer Team
Version: 1.0.0
"""

__version__ = "1.0.0"
__author__ = "NasdaqHalalyzer Team"
__description__ = "NASDAQ Stock Analysis Platform"

# Package imports
from .config import Config, load_config
from .database import DatabaseManager
from .api import NasdaqAPI

__all__ = [
    "Config",
    "load_config",
    "DatabaseManager", 
    "NasdaqAPI",
]
