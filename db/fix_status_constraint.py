"""
Fix status CHECK constraint to include 'processing'
"""
import psycopg2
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

def fix_status_constraint():
    """Drop and recreate status CHECK constraint with 'processing' included"""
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
        
        print("Fixing status CHECK constraint...")
        
        # Drop the existing constraint
        print("Dropping old constraint...")
        cursor.execute("ALTER TABLE invoices DROP CONSTRAINT IF EXISTS invoices_status_check;")
        
        # Add new constraint with 'processing' included
        print("Adding new constraint with 'processing' status...")
        cursor.execute("""
            ALTER TABLE invoices 
            ADD CONSTRAINT invoices_status_check 
            CHECK (status IN ('pending', 'processing', 'approved', 'rejected', 'on_hold', 'paid'));
        """)
        
        # Commit changes
        conn.commit()
        print("\nStatus constraint fixed successfully!")
        print("Allowed statuses: pending, processing, approved, rejected, on_hold, paid")
        
        cursor.close()
        conn.close()
        
    except Exception as e:
        print(f"\nError fixing constraint: {str(e)}")
        raise

if __name__ == "__main__":
    fix_status_constraint()

# Made with Bob
