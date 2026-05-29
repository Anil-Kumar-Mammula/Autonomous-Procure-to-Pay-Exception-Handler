"""
Run ALTER TABLE commands to make invoice fields nullable
"""
import psycopg2
from psycopg2 import sql
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database connection parameters
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "p2p_agent")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "p1")

def alter_schema():
    """Alter invoices table to allow NULL values"""
    try:
        # Connect to database
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        
        cursor = conn.cursor()
        
        print("Altering invoices table to allow NULL values...")
        
        # Execute ALTER TABLE commands
        # Note: invoice_number was renamed to invoice_id
        alter_commands = [
            "ALTER TABLE invoices ALTER COLUMN invoice_id DROP NOT NULL;",
            "ALTER TABLE invoices ALTER COLUMN vendor_id DROP NOT NULL;",
            "ALTER TABLE invoices ALTER COLUMN line_items DROP NOT NULL;",
            "ALTER TABLE invoices ALTER COLUMN total DROP NOT NULL;",
            "ALTER TABLE invoices ALTER COLUMN invoice_date DROP NOT NULL;"
        ]
        
        for command in alter_commands:
            print(f"Executing: {command}")
            cursor.execute(command)
        
        # Commit changes
        conn.commit()
        print("\nSchema altered successfully!")
        print("Invoice fields are now nullable and can be populated during processing.")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"\nError altering schema: {str(e)}")
        raise

if __name__ == "__main__":
    alter_schema()

# Made with Bob
