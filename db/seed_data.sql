-- Seed data for mock ERP system

-- Insert vendors
INSERT INTO vendors (name, gstin, pan, email, phone, bank_account, ifsc, status, risk_score, approved_by) VALUES
('Tech Solutions Pvt Ltd', '29AABCT1332L1Z5', 'AABCT1332L', 'accounts@techsolutions.com', '+91-9876543210', '1234567890', 'HDFC0001234', 'active', 15, 'John Manager'),
('Office Supplies Inc', '27AACCS5343M1Z8', 'AACCS5343M', 'billing@officesupplies.com', '+91-9876543211', '2345678901', 'ICIC0002345', 'active', 25, 'Jane Director'),
('Industrial Equipment Co', '29AABCI9876N1Z3', 'AABCI9876N', 'finance@indequip.com', '+91-9876543212', '3456789012', 'SBI00003456', 'active', 10, 'John Manager'),
('Global Traders Ltd', '27AACGT4567P1Z1', 'AACGT4567P', 'payments@globaltraders.com', '+91-9876543213', '4567890123', 'AXIS0004567', 'active', 30, 'Jane Director'),
('Premium Services', '29AABPS7890Q1Z9', 'AABPS7890Q', 'accounts@premiumservices.com', '+91-9876543214', '5678901234', 'HDFC0005678', 'blocked', 85, 'John Manager'),
('Reliable Vendors Pvt Ltd', '27AACRV1234R1Z7', 'AACRV1234R', 'billing@reliablevendors.com', '+91-9876543215', '6789012345', 'ICIC0006789', 'active', 5, 'Jane Director');

-- Insert purchase orders
INSERT INTO purchase_orders (vendor_id, line_items, unit_prices, qty, total, raised_by, approved_date, status) VALUES
(1, '[{"item": "Laptop Dell XPS 15", "code": "LAP001"}, {"item": "Wireless Mouse", "code": "MOU001"}]', '[85000.00, 1500.00]', '[10, 20]', 880000.00, 'Procurement Team', '2024-01-15', 'approved'),
(2, '[{"item": "Office Chair Premium", "code": "CHR001"}, {"item": "Desk Lamp LED", "code": "LMP001"}]', '[12000.00, 2500.00]', '[25, 30]', 375000.00, 'Admin Team', '2024-01-20', 'approved'),
(3, '[{"item": "Industrial Printer", "code": "PRT001"}]', '[125000.00]', '[5]', 625000.00, 'IT Team', '2024-01-25', 'approved'),
(4, '[{"item": "Server Rack 42U", "code": "SRV001"}, {"item": "Network Switch 48 Port", "code": "NET001"}]', '[45000.00, 35000.00]', '[3, 5]', 310000.00, 'IT Team', '2024-02-01', 'approved'),
(6, '[{"item": "Projector 4K", "code": "PRJ001"}, {"item": "Conference Phone", "code": "PHN001"}]', '[65000.00, 25000.00]', '[2, 3]', 205000.00, 'Admin Team', '2024-02-05', 'approved');

-- Insert goods receipts
INSERT INTO goods_receipts (po_id, received_qty, received_date, warehouse, inspector, quality_status, discrepancies) VALUES
(1, '[10, 20]', '2024-01-20', 'Warehouse A', 'Inspector Kumar', 'passed', NULL),
(2, '[25, 30]', '2024-01-25', 'Warehouse B', 'Inspector Sharma', 'passed', NULL),
(3, '[5]', '2024-01-30', 'Warehouse A', 'Inspector Kumar', 'passed', NULL),
(4, '[3, 4]', '2024-02-05', 'Warehouse C', 'Inspector Patel', 'partial', 'Only 4 network switches received instead of 5'),
(5, '[2, 3]', '2024-02-10', 'Warehouse B', 'Inspector Sharma', 'passed', NULL);

-- Insert policy rules
INSERT INTO policy_rules (category, tolerance_pct, max_auto_approve, escalation_threshold, approval_chain, active, description) VALUES
('price_variance', 5.00, 50000.00, 100000.00, '["manager", "director", "cfo"]', true, 'Price variance tolerance for invoice matching'),
('quantity_variance', 2.00, 30000.00, 75000.00, '["manager", "director"]', true, 'Quantity variance tolerance for GRN matching'),
('three_way_match', 0.00, 100000.00, 250000.00, '["manager", "director", "cfo"]', true, 'Three-way match policy for PO-GRN-Invoice'),
('vendor_risk', 50.00, 25000.00, 50000.00, '["manager", "director"]', true, 'Vendor risk score threshold for auto-approval'),
('duplicate_invoice', 0.00, 0.00, 0.00, '["manager"]', true, 'Duplicate invoice detection policy'),
('blocked_vendor', 0.00, 0.00, 0.00, '["director", "cfo"]', true, 'Policy for blocked vendor invoices');

-- Insert sample invoices (some with exceptions)
INSERT INTO invoices (invoice_number, vendor_id, po_id, grn_id, line_items, total, invoice_date, due_date, status, exception_type, file_path) VALUES
('INV-2024-001', 1, 1, 1, '[{"item": "Laptop Dell XPS 15", "code": "LAP001", "qty": 10, "price": 85000.00}, {"item": "Wireless Mouse", "code": "MOU001", "qty": 20, "price": 1500.00}]', 880000.00, '2024-01-22', '2024-02-21', 'approved', NULL, '/uploads/inv-2024-001.pdf'),
('INV-2024-002', 2, 2, 2, '[{"item": "Office Chair Premium", "code": "CHR001", "qty": 25, "price": 12500.00}, {"item": "Desk Lamp LED", "code": "LMP001", "qty": 30, "price": 2500.00}]', 387500.00, '2024-01-27', '2024-02-26', 'pending', 'price_variance', '/uploads/inv-2024-002.pdf'),
('INV-2024-003', 3, 3, 3, '[{"item": "Industrial Printer", "code": "PRT001", "qty": 5, "price": 125000.00}]', 625000.00, '2024-02-01', '2024-03-02', 'approved', NULL, '/uploads/inv-2024-003.pdf'),
('INV-2024-004', 4, 4, 4, '[{"item": "Server Rack 42U", "code": "SRV001", "qty": 3, "price": 45000.00}, {"item": "Network Switch 48 Port", "code": "NET001", "qty": 5, "price": 35000.00}]', 310000.00, '2024-02-07', '2024-03-08', 'pending', 'quantity_mismatch', '/uploads/inv-2024-004.pdf'),
('INV-2024-005', 5, NULL, NULL, '[{"item": "Consulting Services", "code": "SRV999", "qty": 1, "price": 150000.00}]', 150000.00, '2024-02-10', '2024-03-11', 'on_hold', 'blocked_vendor', '/uploads/inv-2024-005.pdf'),
('INV-2024-006', 6, 5, 5, '[{"item": "Projector 4K", "code": "PRJ001", "qty": 2, "price": 65000.00}, {"item": "Conference Phone", "code": "PHN001", "qty": 3, "price": 25000.00}]', 205000.00, '2024-02-12', '2024-03-13', 'approved', NULL, '/uploads/inv-2024-006.pdf');

-- Insert audit log entries
INSERT INTO audit_log (invoice_id, agent_name, action, reasoning, outcome, human_override, metadata) VALUES
(1, 'orchestrator', 'invoice_received', 'New invoice uploaded via API', 'success', false, '{"source": "api", "file_size": "245KB"}'),
(1, 'parser_agent', 'document_parsed', 'Successfully extracted all fields from PDF', 'success', false, '{"confidence": 0.98}'),
(1, 'erp_agent', 'three_way_match', 'PO, GRN, and Invoice matched successfully', 'success', false, '{"variance": 0.0}'),
(1, 'orchestrator', 'invoice_approved', 'Auto-approved based on policy rules', 'approved', false, '{"approval_amount": 880000.00}'),
(2, 'orchestrator', 'invoice_received', 'New invoice uploaded via API', 'success', false, '{"source": "api", "file_size": "198KB"}'),
(2, 'parser_agent', 'document_parsed', 'Successfully extracted all fields from PDF', 'success', false, '{"confidence": 0.95}'),
(2, 'erp_agent', 'three_way_match', 'Price variance detected: 3.33%', 'exception', false, '{"variance": 3.33, "threshold": 5.0}'),
(2, 'classifier_agent', 'exception_classified', 'Price variance within tolerance but requires review', 'pending', false, '{"severity": "medium"}');

-- Insert exception queue entries
INSERT INTO exception_queue (invoice_id, exception_type, severity, assigned_to, status, sla_deadline, resolution_notes) VALUES
(2, 'price_variance', 'medium', 'AP Manager', 'open', '2024-02-28 17:00:00', NULL),
(4, 'quantity_mismatch', 'high', 'AP Manager', 'in_progress', '2024-02-27 17:00:00', 'Contacted supplier for clarification on quantity discrepancy'),
(5, 'blocked_vendor', 'critical', 'Director', 'escalated', '2024-02-25 17:00:00', 'Vendor blocked due to compliance issues. Requires director approval.');

-- Insert supplier communications
INSERT INTO supplier_comms (invoice_id, vendor_id, direction, subject, body, sent_at, status, thread_id) VALUES
(2, 2, 'sent', 'Invoice INV-2024-002 - Price Variance Query', 'Dear Office Supplies Inc,\n\nWe have received your invoice INV-2024-002. Our system has detected a price variance of 3.33% compared to the original PO.\n\nCould you please clarify the price difference?\n\nBest regards,\nAP Team', '2024-01-28 10:30:00', 'sent', 'thread-inv-002-001'),
(4, 4, 'sent', 'Invoice INV-2024-004 - Quantity Mismatch', 'Dear Global Traders Ltd,\n\nRegarding invoice INV-2024-004, we received only 4 network switches instead of the invoiced 5 units.\n\nPlease confirm if this is correct or if we should expect the remaining unit.\n\nBest regards,\nAP Team', '2024-02-08 14:15:00', 'sent', 'thread-inv-004-001'),
(4, 4, 'received', 'Re: Invoice INV-2024-004 - Quantity Mismatch', 'Dear AP Team,\n\nThank you for bringing this to our attention. We will ship the remaining network switch by end of this week.\n\nPlease hold the invoice payment until the complete delivery is confirmed.\n\nBest regards,\nGlobal Traders Ltd', '2024-02-09 09:45:00', 'replied', 'thread-inv-004-001');

-- Update replied_at for received communication
UPDATE supplier_comms SET replied_at = '2024-02-09 09:45:00' WHERE comm_id = 3;

-- Made with Bob
