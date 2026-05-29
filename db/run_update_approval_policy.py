"""
Run the approval policy update script
"""
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from db.database import get_db_context
from sqlalchemy import text

def run_update():
    """Run the approval policy update"""
    try:
        # Read SQL file
        sql_file = Path(__file__).parent / "update_approval_policy.sql"
        with open(sql_file, 'r') as f:
            sql_content = f.read()
        
        # Split into individual statements
        statements = [s.strip() for s in sql_content.split(';') if s.strip() and not s.strip().startswith('--')]
        
        with get_db_context() as db:
            for statement in statements:
                if statement:
                    print(f"Executing: {statement[:100]}...")
                    result = db.execute(text(statement))
                    
                    # If it's a SELECT, print results
                    if statement.strip().upper().startswith('SELECT'):
                        rows = result.fetchall()
                        for row in rows:
                            print(f"  {row}")
            
            db.commit()
            print("\n[SUCCESS] Approval policy updated successfully!")
            print("New settings:")
            print("  - Max auto-approve: Rs.300,000")
            print("  - Auto-approve range: 90% to 105% of PO price")
            
    except Exception as e:
        print(f"[ERROR] Error updating approval policy: {e}")
        raise

if __name__ == "__main__":
    run_update()

# Made with Bob
