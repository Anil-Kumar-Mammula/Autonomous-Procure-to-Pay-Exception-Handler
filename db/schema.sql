-- Drop existing tables if they exist
DROP TABLE IF EXISTS supplier_comms CASCADE;
DROP TABLE IF EXISTS exception_queue CASCADE;
DROP TABLE IF EXISTS audit_log CASCADE;
DROP TABLE IF EXISTS policy_rules CASCADE;
DROP TABLE IF EXISTS invoices CASCADE;
DROP TABLE IF EXISTS goods_receipts CASCADE;
DROP TABLE IF EXISTS purchase_orders CASCADE;
DROP TABLE IF EXISTS vendors CASCADE;

-- Table 1: vendors
CREATE TABLE vendors (
    vendor_id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    gstin VARCHAR(15) UNIQUE,
    pan VARCHAR(10) UNIQUE,
    email VARCHAR(255) NOT NULL,
    phone VARCHAR(20),
    bank_account VARCHAR(50),
    ifsc VARCHAR(11),
    status VARCHAR(20) DEFAULT 'active' CHECK (status IN ('active', 'inactive', 'blocked')),
    risk_score INTEGER DEFAULT 0 CHECK (risk_score BETWEEN 0 AND 100),
    approved_by VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 2: purchase_orders
CREATE TABLE purchase_orders (
    po_id SERIAL PRIMARY KEY,
    vendor_id INTEGER NOT NULL REFERENCES vendors(vendor_id),
    line_items JSONB NOT NULL,
    unit_prices JSONB NOT NULL,
    qty JSONB NOT NULL,
    total DECIMAL(15, 2) NOT NULL,
    raised_by VARCHAR(100) NOT NULL,
    approved_date DATE,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'closed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 3: goods_receipts
CREATE TABLE goods_receipts (
    grn_id SERIAL PRIMARY KEY,
    po_id INTEGER NOT NULL REFERENCES purchase_orders(po_id),
    received_qty JSONB NOT NULL,
    received_date DATE NOT NULL,
    warehouse VARCHAR(100),
    inspector VARCHAR(100),
    quality_status VARCHAR(20) DEFAULT 'pending' CHECK (quality_status IN ('pending', 'passed', 'failed', 'partial')),
    discrepancies TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 4: invoices
CREATE TABLE invoices (
    invoice_id SERIAL PRIMARY KEY,
    invoice_number VARCHAR(100) UNIQUE NOT NULL,
    vendor_id INTEGER NOT NULL REFERENCES vendors(vendor_id),
    po_id INTEGER REFERENCES purchase_orders(po_id),
    grn_id INTEGER REFERENCES goods_receipts(grn_id),
    line_items JSONB NOT NULL,
    total DECIMAL(15, 2) NOT NULL,
    invoice_date DATE NOT NULL,
    due_date DATE,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'on_hold', 'paid')),
    exception_type VARCHAR(50),
    resolution TEXT,
    agent_decision TEXT,
    file_path VARCHAR(500),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 5: policy_rules
CREATE TABLE policy_rules (
    rule_id SERIAL PRIMARY KEY,
    category VARCHAR(50) NOT NULL,
    tolerance_pct DECIMAL(5, 2) DEFAULT 0.00,
    max_auto_approve DECIMAL(15, 2) DEFAULT 0.00,
    escalation_threshold DECIMAL(15, 2) DEFAULT 0.00,
    approval_chain JSONB,
    active BOOLEAN DEFAULT true,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 6: audit_log
CREATE TABLE audit_log (
    log_id SERIAL PRIMARY KEY,
    invoice_id INTEGER REFERENCES invoices(invoice_id),
    agent_name VARCHAR(100) NOT NULL,
    action VARCHAR(100) NOT NULL,
    reasoning TEXT,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    outcome VARCHAR(50),
    human_override BOOLEAN DEFAULT false,
    metadata JSONB
);

-- Table 7: exception_queue
CREATE TABLE exception_queue (
    queue_id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(invoice_id),
    exception_type VARCHAR(50) NOT NULL,
    severity VARCHAR(20) DEFAULT 'medium' CHECK (severity IN ('low', 'medium', 'high', 'critical')),
    assigned_to VARCHAR(100),
    status VARCHAR(20) DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'resolved', 'escalated')),
    sla_deadline TIMESTAMP,
    resolution_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Table 8: supplier_comms
CREATE TABLE supplier_comms (
    comm_id SERIAL PRIMARY KEY,
    invoice_id INTEGER NOT NULL REFERENCES invoices(invoice_id),
    vendor_id INTEGER NOT NULL REFERENCES vendors(vendor_id),
    direction VARCHAR(10) CHECK (direction IN ('sent', 'received')),
    subject VARCHAR(255),
    body TEXT,
    sent_at TIMESTAMP,
    replied_at TIMESTAMP,
    thread_id VARCHAR(255),
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'sent', 'delivered', 'replied', 'failed')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for better query performance
CREATE INDEX idx_vendors_status ON vendors(status);
CREATE INDEX idx_vendors_email ON vendors(email);
CREATE INDEX idx_po_vendor ON purchase_orders(vendor_id);
CREATE INDEX idx_po_status ON purchase_orders(status);
CREATE INDEX idx_grn_po ON goods_receipts(po_id);
CREATE INDEX idx_invoices_vendor ON invoices(vendor_id);
CREATE INDEX idx_invoices_status ON invoices(status);
CREATE INDEX idx_invoices_po ON invoices(po_id);
CREATE INDEX idx_audit_invoice ON audit_log(invoice_id);
CREATE INDEX idx_audit_timestamp ON audit_log(timestamp);
CREATE INDEX idx_exception_invoice ON exception_queue(invoice_id);
CREATE INDEX idx_exception_status ON exception_queue(status);
CREATE INDEX idx_comms_invoice ON supplier_comms(invoice_id);
CREATE INDEX idx_comms_vendor ON supplier_comms(vendor_id);

-- Create updated_at trigger function
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

-- Apply triggers to tables with updated_at
CREATE TRIGGER update_vendors_updated_at BEFORE UPDATE ON vendors
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_purchase_orders_updated_at BEFORE UPDATE ON purchase_orders
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_goods_receipts_updated_at BEFORE UPDATE ON goods_receipts
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_invoices_updated_at BEFORE UPDATE ON invoices
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_policy_rules_updated_at BEFORE UPDATE ON policy_rules
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_exception_queue_updated_at BEFORE UPDATE ON exception_queue
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Made with Bob
