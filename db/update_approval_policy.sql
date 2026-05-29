-- Update price variance policy for new auto-approval rules
-- New rules:
-- 1. Max auto-approve limit: ₹300,000
-- 2. Auto-approve if invoice is between 90% and 105% of PO price
-- 3. Tolerance: 10% (to cover both -10% and +5% range)

UPDATE policy_rules 
SET tolerance_pct = 10.00,
    max_auto_approve = 300000.00,
    description = 'Auto-approve if invoice is 90-105% of PO price, up to ₹300,000'
WHERE category = 'price_variance';

-- Verify the update
SELECT category, tolerance_pct, max_auto_approve, escalation_threshold, description
FROM policy_rules
WHERE category = 'price_variance';

-- Made with Bob
