from db.database import get_db_context
from sqlalchemy import text

with get_db_context() as db:
    result = db.execute(text('''
        SELECT id, invoice_id, vendor_id, total, status, exception_type, created_at 
        FROM invoices 
        ORDER BY id DESC 
        LIMIT 5
    ''')).fetchall()
    
    print("\n=== Recent Invoices ===")
    for r in result:
        print(f"\nID: {r[0]}")
        print(f"  Invoice#: {r[1]}")
        print(f"  Vendor ID: {r[2]}")
        print(f"  Total: {r[3]}")
        print(f"  Status: {r[4]}")
        print(f"  Exception: {r[5]}")
        print(f"  Created: {r[6]}")

# Made with Bob
