"""
ERP Matcher Agent - Performs PO/GRN matching and three-way match
"""
from typing import Dict, Any, Optional
from loguru import logger
from mcp_servers.erp_mcp import erp_mcp
from mcp_servers.audit_mcp import audit_mcp
from agents.exception_handler import exception_handler


class ERPMatcherAgent:
    """
    Agent responsible for matching invoices with PO and GRN data
    """
    
    def __init__(self):
        self.name = "erp_agent"
        logger.info("ERP Matcher Agent initialized")
    
    def match_invoice(
        self,
        invoice_data: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Main method to match invoice with ERP data
        
        Args:
            invoice_data: Extracted invoice data
            invoice_id: Invoice ID for audit logging
            
        Returns:
            Match result with exceptions if any
        """
        try:
            logger.info(f"Starting ERP matching for invoice {invoice_data.get('invoice_number')}")
            
            # Step 1: Lookup vendor
            vendor_result = self.lookup_vendor(invoice_data)
            
            if "error" in vendor_result:
                exception_details = exception_handler.get_exception_details("vendor_not_found")
                return {
                    "match_status": "failed",
                    "exception_type": "vendor_not_found",
                    "exception_reason": exception_details["reason"],
                    "action_required": exception_details["action_required"],
                    "severity": exception_details["severity"],
                    "details": vendor_result
                }
            
            vendor = vendor_result["vendor"]
            
            # Check vendor status
            if vendor["status"] == "blocked":
                if invoice_id:
                    audit_mcp.log_action(
                        id=invoice_id,
                        agent_name=self.name,
                        action="vendor_check",
                        reasoning=f"Vendor {vendor['name']} is blocked",
                        outcome="blocked"
                    )
                
                exception_details = exception_handler.get_exception_details("blocked_vendor")
                return {
                    "match_status": "blocked",
                    "exception_type": "blocked_vendor",
                    "exception_reason": exception_details["reason"],
                    "action_required": exception_details["action_required"],
                    "severity": exception_details["severity"],
                    "vendor": vendor,
                    "details": {"reason": f"Vendor {vendor['name']} is blocked in ERP system"}
                }
            
            # Step 2: Fetch PO if referenced
            po_result = None
            if invoice_data.get("po_number"):
                po_result = self.fetch_po(invoice_data["po_number"])
                
                if "error" in po_result:
                    if invoice_id:
                        audit_mcp.log_action(
                            id=invoice_id,
                            agent_name=self.name,
                            action="po_lookup",
                            reasoning=f"PO {invoice_data['po_number']} not found",
                            outcome="not_found"
                        )
                    
                    exception_details = exception_handler.get_exception_details("missing_po")
                    return {
                        "match_status": "exception",
                        "exception_type": "missing_po",
                        "exception_reason": exception_details["reason"],
                        "action_required": exception_details["action_required"],
                        "severity": exception_details["severity"],
                        "vendor": vendor,
                        "details": po_result
                    }
            else:
                # No PO referenced
                if invoice_id:
                    audit_mcp.log_action(
                        id=invoice_id,
                        agent_name=self.name,
                        action="po_check",
                        reasoning="No PO number referenced in invoice",
                        outcome="no_po"
                    )
                
                exception_details = exception_handler.get_exception_details("missing_po")
                return {
                    "match_status": "exception",
                    "exception_type": "missing_po",
                    "exception_reason": exception_details["reason"],
                    "action_required": exception_details["action_required"],
                    "severity": exception_details["severity"],
                    "vendor": vendor,
                    "details": {"reason": "Invoice does not reference a PO"}
                }
            
            po = po_result["po"]
            
            # Step 3: Calculate price variance (PO vs Invoice)
            po_total = po["total"]
            invoice_total = invoice_data.get("total", 0)
            price_variance_pct = ((invoice_total - po_total) / po_total) * 100 if po_total > 0 else 0
            
            # Step 4: New Auto-approval logic
            # Policy: Auto-approve if invoice is between 90% and 105% of PO price (up to Rs.300,000)
            # This means: -10% <= variance <= +5%
            
            # Check if invoice amount is within auto-approval limit
            max_auto_approve = 300000.00  # Rs.3 lakhs
            
            # Calculate if invoice is in the 90%-105% range
            is_within_range = -10 <= price_variance_pct <= 5
            is_within_amount_limit = invoice_total <= max_auto_approve
            
            if is_within_range and is_within_amount_limit:
                # Auto-approve
                if invoice_id:
                    audit_mcp.log_action(
                        id=invoice_id,
                        agent_name=self.name,
                        action="auto_approved",
                        reasoning=f"Invoice price variance {price_variance_pct:.1f}% is within auto-approval range (90%-105% of PO) and amount Rs.{invoice_total:,.2f} is within limit",
                        outcome="approved"
                    )
                
                return {
                    "match_status": "matched",
                    "exception_type": None,
                    "auto_approved": True,
                    "approval_reason": f"Price variance {price_variance_pct:.1f}% within 90%-105% range, amount within Rs.{max_auto_approve:,.0f} limit",
                    "po_total": po_total,
                    "invoice_total": invoice_total,
                    "price_variance_pct": round(price_variance_pct, 2),
                    "vendor": vendor,
                    "po": po
                }
            
            # If not within range or exceeds amount limit, put on hold
            exception_details = exception_handler.get_exception_details("price_variance")
            
            # Determine the reason for hold
            if not is_within_range and not is_within_amount_limit:
                hold_reason = f"Price variance {price_variance_pct:.1f}% outside 90%-105% range AND amount Rs.{invoice_total:,.2f} exceeds Rs.{max_auto_approve:,.0f} limit"
            elif not is_within_range:
                hold_reason = f"Price variance {price_variance_pct:.1f}% outside auto-approval range (90%-105% of PO)"
            else:
                hold_reason = f"Invoice amount Rs.{invoice_total:,.2f} exceeds auto-approval limit of Rs.{max_auto_approve:,.0f}"
            
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="on_hold",
                    reasoning=hold_reason,
                    outcome="on_hold"
                )
            
            return {
                "match_status": "exception",
                "exception_type": "price_variance",
                "exception_reason": exception_details["reason"],
                "action_required": exception_details["action_required"],
                "severity": exception_details["severity"],
                "po_total": po_total,
                "invoice_total": invoice_total,
                "price_variance_pct": round(price_variance_pct, 2),
                "hold_reason": hold_reason,
                "vendor": vendor,
                "po": po
            }
            
            # If we reach here, something unexpected happened
            logger.warning("Unexpected code path in ERP matching")
            return {
                "match_status": "matched",
                "exception_type": None,
                "po_total": po_total,
                "invoice_total": invoice_total,
                "price_variance_pct": round(price_variance_pct, 2),
                "vendor": vendor,
                "po": po
            }
            
        except Exception as e:
            logger.error(f"Error in ERP matching: {str(e)}")
            
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="erp_match_failed",
                    reasoning=f"ERP matching failed: {str(e)}",
                    outcome="error"
                )
            
            return {"error": str(e)}
    
    def lookup_vendor(self, invoice_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Lookup vendor in ERP system using cascading fallback strategy
        Priority: GSTIN > PAN > Name (no email matching)
        
        Args:
            invoice_data: Invoice data with vendor information
            
        Returns:
            Vendor details
        """
        try:
            vendor = None
            lookup_method = None
            
            # Strategy 1: Try lookup by GSTIN (most reliable)
            if invoice_data.get("vendor_gstin"):
                vendor = erp_mcp.get_vendor(gstin=invoice_data["vendor_gstin"])
                if "error" not in vendor:
                    lookup_method = "GSTIN"
                    logger.info(f"✓ Vendor found by GSTIN: {vendor['name']} (GSTIN: {vendor['gstin']})")
                    return {"vendor": vendor, "lookup_method": lookup_method, "confidence": "high"}
            
            # Strategy 2: Try lookup by PAN
            if invoice_data.get("vendor_pan"):
                vendor = erp_mcp.get_vendor(pan=invoice_data["vendor_pan"])
                if "error" not in vendor:
                    lookup_method = "PAN"
                    logger.info(f"✓ Vendor found by PAN: {vendor['name']} (PAN: {vendor['pan']})")
                    return {"vendor": vendor, "lookup_method": lookup_method, "confidence": "high"}
            
            # Strategy 3: Try lookup by name (fuzzy match)
            if invoice_data.get("vendor_name"):
                vendor = erp_mcp.get_vendor(name=invoice_data["vendor_name"])
                if "error" not in vendor:
                    lookup_method = "Name (fuzzy match)"
                    logger.info(f"✓ Vendor found by name: {vendor['name']}")
                    logger.warning(f"⚠ Vendor matched by name only - manual verification recommended")
                    return {"vendor": vendor, "lookup_method": lookup_method, "confidence": "medium"}
            
            # Vendor not found by any method
            logger.warning(f"✗ Vendor not found for invoice")
            logger.info(f"Attempted lookups: GSTIN={invoice_data.get('vendor_gstin')}, "
                       f"PAN={invoice_data.get('vendor_pan')}, "
                       f"Name={invoice_data.get('vendor_name')}")
            return {"error": "Vendor not found in ERP system"}
            
        except Exception as e:
            logger.error(f"Error looking up vendor: {str(e)}")
            return {"error": str(e)}
    
    def fetch_po(self, po_number: str) -> Dict[str, Any]:
        """
        Fetch purchase order details
        
        Args:
            po_number: PO number from invoice
            
        Returns:
            PO details
        """
        try:
            # Extract PO ID from number (assuming format PO-{id})
            # In real system, would query by PO number
            if po_number.startswith("PO-") or po_number.startswith("po-"):
                po_id = int(po_number.split("-")[1])
            else:
                # Try to parse as integer
                try:
                    po_id = int(po_number)
                except ValueError:
                    return {"error": f"Invalid PO number format: {po_number}"}
            
            po = erp_mcp.get_po(po_id)
            
            if "error" in po:
                logger.warning(f"PO not found: {po_number}")
                return po
            
            logger.info(f"PO found: {po_number}")
            return {"po": po}
            
        except Exception as e:
            logger.error(f"Error fetching PO: {str(e)}")
            return {"error": str(e)}
    
    def check_grn(self, po_id: int) -> Dict[str, Any]:
        """
        Check for goods receipt note
        
        Args:
            po_id: Purchase order ID
            
        Returns:
            GRN details
        """
        try:
            grn = erp_mcp.get_grn(po_id=po_id)
            
            if "error" in grn:
                logger.warning(f"GRN not found for PO {po_id}")
                return grn
            
            logger.info(f"GRN found for PO {po_id}: {grn['grn_id']}")
            return {"grn": grn}
            
        except Exception as e:
            logger.error(f"Error checking GRN: {str(e)}")
            return {"error": str(e)}
    
    def run_3way_match(
        self,
        po_id: int,
        grn_id: int,
        invoice_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Run three-way match between PO, GRN, and Invoice
        
        Args:
            po_id: Purchase order ID
            grn_id: GRN ID
            invoice_data: Invoice data
            
        Returns:
            Match result
        """
        try:
            # Prepare invoice data for matching
            match_data = {
                "total": invoice_data.get("total", 0),
                "qty": [item.get("quantity", 0) for item in invoice_data.get("line_items", [])]
            }
            
            result = erp_mcp.run_3way_match(po_id, grn_id, match_data)
            
            logger.info(f"3-way match result: {result.get('match_status')}")
            return result
            
        except Exception as e:
            logger.error(f"Error in 3-way match: {str(e)}")
            return {"error": str(e)}
    
    def apply_tolerance(self, variance_pct: float, amount: float) -> Dict[str, Any]:
        """
        Apply policy tolerance to variance
        
        Args:
            variance_pct: Variance percentage
            amount: Invoice amount
            
        Returns:
            Tolerance check result
        """
        try:
            # Check price variance tolerance
            tolerance_result = erp_mcp.apply_tolerance(variance_pct, "price_variance")
            
            if "error" in tolerance_result:
                return tolerance_result
            
            # Additional check: if amount is high, may need escalation
            if amount > tolerance_result.get("escalation_threshold", float('inf')):
                tolerance_result["requires_escalation"] = True
                tolerance_result["reason"] = f"Amount ₹{amount:,.2f} exceeds escalation threshold"
            
            logger.info(f"Tolerance check: {tolerance_result.get('action')}")
            return tolerance_result
            
        except Exception as e:
            logger.error(f"Error applying tolerance: {str(e)}")
            return {"error": str(e)}
    
    def check_duplicate_invoice(self, invoice_number: str, vendor_id: int) -> Dict[str, Any]:
        """
        Check if invoice is a duplicate
        
        Args:
            invoice_number: Invoice number
            vendor_id: Vendor ID
            
        Returns:
            Duplicate check result
        """
        try:
            from sqlalchemy import text
            from db.database import get_db_context
            
            with get_db_context() as db:
                query = text("""
                    SELECT id, status, created_at
                    FROM invoices
                    WHERE invoice_id = :invoice_number
                    AND vendor_id = :vendor_id
                    ORDER BY created_at DESC
                    LIMIT 1
                """)
                
                result = db.execute(query, {
                    "invoice_number": invoice_number,
                    "vendor_id": vendor_id
                }).fetchone()
                
                if result:
                    return {
                        "is_duplicate": True,
                        "existing_invoice_id": result[0],
                        "existing_status": result[1],
                        "created_at": result[2].isoformat()
                    }
                else:
                    return {
                        "is_duplicate": False
                    }
                    
        except Exception as e:
            logger.error(f"Error checking duplicate: {str(e)}")
            return {"error": str(e)}


# Singleton instance
erp_agent = ERPMatcherAgent()

# Made with Bob
