"""
Minimal configuration management for NasdaqHalalyzer

Handles loading configuration from environment variables and .env files.
"""

import os
from typing import Optional
from dotenv import load_dotenv


class Config:
    """Simple configuration class for NasdaqHalalyzer application."""
    
    def __init__(self):
        # Load environment variables
        load_dotenv()
        
        # Database settings
        self.db_host = os.getenv("DB_HOST", "localhost")
        self.db_port = int(os.getenv("DB_PORT", "5432"))
        self.db_name = os.getenv("DB_NAME", "NasdaqHalalyzer")
        self.db_user = os.getenv("DB_USER", "NasdaqHalalyzer")
        self.db_password = os.getenv("DB_PASSWORD")
        self.db_schema = os.getenv("DB_SCHEMA", "NasdaqHalalyzer")
        
        # Build database URL
        self.database_url = (
            f"postgresql://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )
        
        # NASDAQ API settings
        self.nasdaq_api_base_url = os.getenv("NASDAQ_API_BASE_URL", "https://api.nasdaq.com/api")
        self.nasdaq_api_timeout = int(os.getenv("NASDAQ_API_TIMEOUT", "30"))
        
        # Application settings
        self.app_name = os.getenv("APP_NAME", "NasdaqHalalyzer")
        self.app_debug = os.getenv("APP_DEBUG", "false").lower() == "true"


def load_config(env_file: Optional[str] = None) -> Config:
    """
    Load configuration from environment variables and .env file.
    
    Args:
        env_file: Optional path to .env file
        
    Returns:
        Config: Configured application settings
    """
    if env_file and os.path.exists(env_file):
        load_dotenv(env_file)
    
    return Config()


# Global configuration instance
config = load_config()
