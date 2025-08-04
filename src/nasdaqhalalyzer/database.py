"""
Simple database connection manager for NasdaqHalalyzer
"""

import psycopg2
from psycopg2.extras import RealDictCursor
from typing import Optional, Dict, Any, List
import json
from .config import config


class DatabaseManager:
    """Simple PostgreSQL database connection manager."""
    
    def __init__(self):
        self.connection = None
        
    def connect(self) -> bool:
        """Connect to PostgreSQL database with safe session-level performance optimizations."""
        try:
            self.connection = psycopg2.connect(
                host=config.db_host,
                port=config.db_port,
                database=config.db_name,
                user=config.db_user,
                password=config.db_password,
                cursor_factory=RealDictCursor
            )
            
            # Set search path to our schema
            with self.connection.cursor() as cursor:
                cursor.execute(f'SET search_path TO "{config.db_schema}"')
                
                # Only safe session-level performance tuning (no superuser required)
                cursor.execute("SET synchronous_commit = OFF")           # Don't wait for WAL flush - safe
                
                self.connection.commit()
                
            print(f"Connected to database: {config.db_name} (with performance optimizations)")
            return True
            
        except Exception as e:
            print(f"Database connection failed: {e}")
            return False
    
    def disconnect(self):
        """Close database connection."""
        if self.connection:
            self.connection.close()
            self.connection = None
            print("Database connection closed")
    
    def execute_query(self, query, params=None):
        """Execute a query and return results."""
        if not self.connection:
            raise Exception("Database not connected")
            
        with self.connection.cursor(cursor_factory=RealDictCursor) as cursor:
            cursor.execute(query, params)
            return cursor.fetchall()
    
    def execute_insert(self, query: str, params: Optional[tuple] = None) -> bool:
        """Execute an INSERT/UPDATE/DELETE query."""
        if not self.connection:
            raise Exception("No database connection")
            
        try:
            with self.connection.cursor() as cursor:
                cursor.execute(query, params)
                self.connection.commit()
                return True
        except Exception as e:
            print(f"Insert execution failed: {e}")
            self.connection.rollback()
            raise
    
    def store_json_response(self, endpoint: str, symbol: str, response_data: Dict[str, Any]) -> bool:
        """Store JSON response in database (simple approach)."""
        try:
            # Create a simple table to store API responses if it doesn't exist
            create_table_query = """
            CREATE TABLE IF NOT EXISTS api_responses (
                id SERIAL PRIMARY KEY,
                endpoint VARCHAR(255) NOT NULL,
                symbol VARCHAR(10),
                response_data JSONB NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
            self.execute_insert(create_table_query)
            
            # Insert the response
            insert_query = """
            INSERT INTO api_responses (endpoint, symbol, response_data)
            VALUES (%s, %s, %s)
            """
            
            self.execute_insert(insert_query, (endpoint, symbol, json.dumps(response_data)))
            print(f"Stored response for {endpoint} - {symbol}")
            return True
            
        except Exception as e:
            print(f"Failed to store JSON response: {e}")
            return False
    
    def get_latest_response(self, endpoint: str, symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Get the latest stored response for an endpoint."""
        try:
            if symbol:
                query = """
                SELECT response_data, created_at 
                FROM api_responses 
                WHERE endpoint = %s AND symbol = %s 
                ORDER BY created_at DESC 
                LIMIT 1
                """
                params = (endpoint, symbol)
            else:
                query = """
                SELECT response_data, created_at 
                FROM api_responses 
                WHERE endpoint = %s 
                ORDER BY created_at DESC 
                LIMIT 1
                """
                params = (endpoint,)
            
            results = self.execute_query(query, params)
            if results:
                return results[0]
            return None
            
        except Exception as e:
            print(f"Failed to get latest response: {e}")
            return None
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()
