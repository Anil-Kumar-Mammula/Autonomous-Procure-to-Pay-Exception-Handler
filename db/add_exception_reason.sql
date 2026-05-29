-- Add exception_reason column to invoices table for clear exception descriptions
ALTER TABLE invoices 
ADD COLUMN IF NOT EXISTS exception_reason TEXT;

-- Add action_required column for specific actions needed
ALTER TABLE invoices 
ADD COLUMN IF NOT EXISTS action_required TEXT;

-- Made with Bob
