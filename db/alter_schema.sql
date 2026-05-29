-- Alter invoices table to allow NULL values for fields that will be populated during processing
-- This allows creating placeholder records on upload before parsing

ALTER TABLE invoices 
    ALTER COLUMN invoice_number DROP NOT NULL,
    ALTER COLUMN vendor_id DROP NOT NULL,
    ALTER COLUMN line_items DROP NOT NULL,
    ALTER COLUMN total DROP NOT NULL,
    ALTER COLUMN invoice_date DROP NOT NULL;

-- Add a comment explaining the change
COMMENT ON TABLE invoices IS 'Invoice records can be created with minimal data on upload, then populated during agent processing';

-- Made with Bob
