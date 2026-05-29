"""
Exception Handler - Centralized exception type definitions with clear reasons and actions
"""
from typing import Dict, Any

class ExceptionHandler:
    """
    Centralized exception handling with clear reasons and required actions
    """
    
    # Exception type definitions with reasons and actions
    EXCEPTION_DEFINITIONS = {
        "vendor_not_found": {
            "display_name": "Vendor Not Found",
            "reason": "The vendor mentioned in the invoice could not be found in our ERP system. This could be because the vendor is not registered, or the vendor details (name, GSTIN, PAN) don't match our records.",
            "action_required": "1. Verify vendor details from the invoice\n2. Check if vendor is registered in ERP\n3. If new vendor, complete vendor onboarding process\n4. If existing vendor, update vendor master data with correct identifiers\n5. Resubmit invoice after vendor registration",
            "severity": "high"
        },
        "blocked_vendor": {
            "display_name": "Blocked Vendor",
            "reason": "The vendor is currently blocked in our system due to compliance issues, payment disputes, or quality concerns. Invoices from blocked vendors cannot be processed.",
            "action_required": "1. Review vendor blocking reason\n2. Contact procurement team for vendor status\n3. Resolve outstanding issues with vendor\n4. Request vendor unblocking if issues are resolved\n5. Invoice will be auto-processed once vendor is unblocked",
            "severity": "critical"
        },
        "missing_po": {
            "display_name": "Missing Purchase Order",
            "reason": "No matching Purchase Order (PO) found for this invoice. All invoices must reference a valid PO number for three-way matching.",
            "action_required": "1. Verify PO number on the invoice\n2. Check if PO exists in ERP system\n3. If PO missing, create PO retroactively (if policy allows)\n4. If PO number incorrect, request corrected invoice from vendor\n5. Ensure PO is approved before resubmitting invoice",
            "severity": "high"
        },
        "missing_grn": {
            "display_name": "Missing Goods Receipt Note",
            "reason": "No Goods Receipt Note (GRN) found for the referenced PO. GRN is required to confirm goods/services were received before payment.",
            "action_required": "1. Verify goods/services have been received\n2. Create GRN in ERP system\n3. Ensure GRN quantity matches PO and invoice\n4. Get GRN approved by warehouse/receiving team\n5. Invoice will be auto-processed once GRN is recorded",
            "severity": "high"
        },
        "price_variance": {
            "display_name": "Price Variance Detected",
            "reason": "The invoice amount differs from the PO amount by more than the acceptable tolerance threshold. This could indicate pricing errors or unauthorized price changes.",
            "action_required": "1. Compare invoice price vs PO price\n2. Check if price variance is within tolerance (typically 5%)\n3. If variance justified, get approval from procurement manager\n4. If pricing error, request corrected invoice from vendor\n5. Update PO if price change was authorized",
            "severity": "medium"
        },
        "quantity_mismatch": {
            "display_name": "Quantity Mismatch",
            "reason": "The invoiced quantity doesn't match the quantity in the GRN. This could indicate partial delivery, over-delivery, or data entry errors.",
            "action_required": "1. Verify actual quantity received (check GRN)\n2. Compare with invoiced quantity\n3. If partial delivery, process partial payment\n4. If over-delivery, verify with procurement team\n5. Request corrected invoice if quantity is wrong",
            "severity": "medium"
        },
        "duplicate_invoice": {
            "display_name": "Duplicate Invoice",
            "reason": "This invoice number already exists in the system. Processing it again would result in duplicate payment to the vendor.",
            "action_required": "1. Verify if this is truly a duplicate or a resubmission\n2. Check the status of the existing invoice in the system\n3. If the existing invoice needs to be replaced, delete it first using the Delete button\n4. After deletion, you can upload the new invoice\n5. If this is an error, contact the vendor to clarify",
            "severity": "critical"
        },
        "tolerance_exceeded": {
            "display_name": "Tolerance Threshold Exceeded",
            "reason": "The variance between invoice, PO, and GRN exceeds the acceptable tolerance limits defined in procurement policy.",
            "action_required": "1. Review all three documents (Invoice, PO, GRN)\n2. Identify source of discrepancy\n3. Get management approval if variance is justified\n4. Request corrected documents if errors found\n5. Escalate to procurement director if amount is significant",
            "severity": "high"
        },
        "invalid_data": {
            "display_name": "Invalid Invoice Data",
            "reason": "The invoice contains invalid or incomplete data that prevents automated processing. This could include missing mandatory fields, invalid formats, or unreadable content.",
            "action_required": "1. Review invoice for data quality issues\n2. Check for missing mandatory fields (date, amount, line items)\n3. Verify data formats (dates, amounts, tax numbers)\n4. Request clearer/corrected invoice from vendor\n5. Ensure invoice meets data quality standards",
            "severity": "medium"
        },
        "policy_violation": {
            "display_name": "Policy Violation",
            "reason": "The invoice violates one or more procurement policies. This could include exceeding approval limits, missing required approvals, or non-compliance with contract terms.",
            "action_required": "1. Identify specific policy violation\n2. Review procurement policy requirements\n3. Get necessary approvals if missing\n4. Verify contract compliance\n5. Escalate to compliance team if needed",
            "severity": "high"
        },
        "unknown": {
            "display_name": "Unknown Exception",
            "reason": "An unexpected issue occurred during invoice processing. The system could not categorize the specific problem.",
            "action_required": "1. Review invoice manually\n2. Check system logs for error details\n3. Contact IT support if technical issue\n4. Escalate to AP manager for manual review\n5. Document issue for system improvement",
            "severity": "medium"
        }
    }
    
    @classmethod
    def get_exception_details(cls, exception_type: str) -> Dict[str, Any]:
        """
        Get detailed information about an exception type
        
        Args:
            exception_type: The exception type code
            
        Returns:
            Dictionary with display_name, reason, action_required, and severity
        """
        return cls.EXCEPTION_DEFINITIONS.get(
            exception_type,
            cls.EXCEPTION_DEFINITIONS["unknown"]
        )
    
    @classmethod
    def format_exception_message(cls, exception_type: str, additional_context: str = "") -> str:
        """
        Format a complete exception message for display
        
        Args:
            exception_type: The exception type code
            additional_context: Additional context-specific information
            
        Returns:
            Formatted exception message
        """
        details = cls.get_exception_details(exception_type)
        
        message = f"{details['display_name']}\n\n"
        message += f"Reason: {details['reason']}\n\n"
        
        if additional_context:
            message += f"Additional Details: {additional_context}\n\n"
        
        message += f"Action Required:\n{details['action_required']}"
        
        return message
    
    @classmethod
    def get_all_exception_types(cls) -> list:
        """Get list of all exception types"""
        return list(cls.EXCEPTION_DEFINITIONS.keys())


# Create singleton instance
exception_handler = ExceptionHandler()

# Made with Bob
