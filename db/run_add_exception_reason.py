"""
Add exception_reason and action_required columns to invoices table
"""
from database import get_db_context
from sqlalchemy import text

def add_exception_columns():
    """Add exception_reason and action_required columns"""
    with get_db_context() as db:
        # Add exception_reason column
        db.execute(text("""
            ALTER TABLE invoices 
            ADD COLUMN IF NOT EXISTS exception_reason TEXT
        """))
        
        # Add action_required column
        db.execute(text("""
            ALTER TABLE invoices 
            ADD COLUMN IF NOT EXISTS action_required TEXT
        """))
        
        db.commit()
        print("SUCCESS: Added exception_reason and action_required columns to invoices table")

if __name__ == "__main__":
    add_exception_columns()

# Made with Bob
