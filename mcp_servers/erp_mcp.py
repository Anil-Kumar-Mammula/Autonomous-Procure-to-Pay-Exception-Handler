"""
ERP MCP Server - Custom MCP wrapping PostgreSQL mock ERP
Exposes get_vendor, get_po, get_grn, post_invoice as tools
"""
import json
from typing import Dict, List, Optional, Any
from datetime import datetime
from sqlalchemy import text
from db.database import get_db_context
from loguru import logger


class ERPMCPServer:
    """
    ERP MCP Server for vendor, PO, GRN, and invoice operations
    """
    
    def __init__(self):
        self.name = "erp_mcp"
        logger.info("ERP MCP Server initialized")
    
    def get_vendor(
        self,
        vendor_id: Optional[int] = None,
        email: Optional[str] = None,
        name: Optional[str] = None,
        gstin: Optional[str] = None,
        pan: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Get vendor details by ID, email, name, GSTIN, or PAN
        
        Args:
            vendor_id: Vendor ID
            email: Vendor email
            name: Vendor name (supports fuzzy matching)
            gstin: Vendor GSTIN
            pan: Vendor PAN
            
        Returns:
            Vendor details dictionary
        """
        try:
            with get_db_context() as db:
                if vendor_id:
                    query = text("""
                        SELECT vendor_id, name, gstin, pan, email, phone,
                               bank_account, ifsc, status, risk_score, approved_by
                        FROM vendors
                        WHERE vendor_id = :vendor_id
                    """)
                    result = db.execute(query, {"vendor_id": vendor_id}).fetchone()
                elif email:
                    query = text("""
                        SELECT vendor_id, name, gstin, pan, email, phone,
                               bank_account, ifsc, status, risk_score, approved_by
                        FROM vendors
                        WHERE LOWER(email) = LOWER(:email)
                    """)
                    result = db.execute(query, {"email": email}).fetchone()
                elif gstin:
                    query = text("""
                        SELECT vendor_id, name, gstin, pan, email, phone,
                               bank_account, ifsc, status, risk_score, approved_by
                        FROM vendors
                        WHERE gstin = :gstin
                    """)
                    result = db.execute(query, {"gstin": gstin}).fetchone()
                elif pan:
                    query = text("""
                        SELECT vendor_id, name, gstin, pan, email, phone,
                               bank_account, ifsc, status, risk_score, approved_by
                        FROM vendors
                        WHERE pan = :pan
                    """)
                    result = db.execute(query, {"pan": pan}).fetchone()
                elif name:
                    # Try exact match first
                    query = text("""
                        SELECT vendor_id, name, gstin, pan, email, phone,
                               bank_account, ifsc, status, risk_score, approved_by
                        FROM vendors
                        WHERE LOWER(name) = LOWER(:name)
                    """)
                    result = db.execute(query, {"name": name}).fetchone()
                    
                    # If no exact match, try fuzzy match
                    if not result:
                        query = text("""
                            SELECT vendor_id, name, gstin, pan, email, phone,
                                   bank_account, ifsc, status, risk_score, approved_by
                            FROM vendors
                            WHERE LOWER(name) LIKE LOWER(:name_pattern)
                            LIMIT 1
                        """)
                        result = db.execute(query, {"name_pattern": f"%{name}%"}).fetchone()
                else:
                    return {"error": "At least one search parameter must be provided"}
                
                if result:
                    return {
                        "vendor_id": result[0],
                        "name": result[1],
                        "gstin": result[2],
                        "pan": result[3],
                        "email": result[4],
                        "phone": result[5],
                        "bank_account": result[6],
                        "ifsc": result[7],
                        "status": result[8],
                        "risk_score": result[9],
                        "approved_by": result[10]
                    }
                else:
                    return {"error": "Vendor not found"}
                    
        except Exception as e:
            logger.error(f"Error getting vendor: {str(e)}")
            return {"error": str(e)}
    
    def get_po(self, po_id: int) -> Dict[str, Any]:
        """
        Get purchase order details
        
        Args:
            po_id: Purchase order ID
            
        Returns:
            PO details dictionary
        """
        try:
            with get_db_context() as db:
                query = text("""
                    SELECT po.po_id, po.vendor_id, v.name as vendor_name, 
                           po.line_items, po.unit_prices, po.qty, po.total, 
                           po.raised_by, po.approved_date, po.status
                    FROM purchase_orders po
                    JOIN vendors v ON po.vendor_id = v.vendor_id
                    WHERE po.po_id = :po_id
                """)
                result = db.execute(query, {"po_id": po_id}).fetchone()
                
                if result:
                    return {
                        "po_id": result[0],
                        "vendor_id": result[1],
                        "vendor_name": result[2],
                        "line_items": result[3],
                        "unit_prices": result[4],
                        "qty": result[5],
                        "total": float(result[6]),
                        "raised_by": result[7],
                        "approved_date": result[8].isoformat() if result[8] else None,
                        "status": result[9]
                    }
                else:
                    return {"error": "Purchase order not found"}
                    
        except Exception as e:
            logger.error(f"Error getting PO: {str(e)}")
            return {"error": str(e)}
    
    def get_grn(self, grn_id: Optional[int] = None, po_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Get goods receipt note details
        
        Args:
            grn_id: GRN ID
            po_id: Purchase order ID
            
        Returns:
            GRN details dictionary
        """
        try:
            with get_db_context() as db:
                if grn_id:
                    query = text("""
                        SELECT grn_id, po_id, received_qty, received_date, 
                               warehouse, inspector, quality_status, discrepancies
                        FROM goods_receipts 
                        WHERE grn_id = :grn_id
                    """)
                    result = db.execute(query, {"grn_id": grn_id}).fetchone()
                elif po_id:
                    query = text("""
                        SELECT grn_id, po_id, received_qty, received_date, 
                               warehouse, inspector, quality_status, discrepancies
                        FROM goods_receipts 
                        WHERE po_id = :po_id
                        ORDER BY received_date DESC
                        LIMIT 1
                    """)
                    result = db.execute(query, {"po_id": po_id}).fetchone()
                else:
                    return {"error": "Either grn_id or po_id must be provided"}
                
                if result:
                    return {
                        "grn_id": result[0],
                        "po_id": result[1],
                        "received_qty": result[2],
                        "received_date": result[3].isoformat() if result[3] else None,
                        "warehouse": result[4],
                        "inspector": result[5],
                        "quality_status": result[6],
                        "discrepancies": result[7]
                    }
                else:
                    return {"error": "GRN not found"}
                    
        except Exception as e:
            logger.error(f"Error getting GRN: {str(e)}")
            return {"error": str(e)}
    
    def run_3way_match(self, po_id: int, grn_id: int, invoice_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run three-way match between PO, GRN, and Invoice
        
        Args:
            po_id: Purchase order ID
            grn_id: GRN ID
            invoice_data: Invoice data dictionary
            
        Returns:
            Match result with variances
        """
        try:
            po = self.get_po(po_id)
            grn = self.get_grn(grn_id=grn_id)
            
            if "error" in po or "error" in grn:
                return {"error": "PO or GRN not found"}
            
            # Calculate variances
            po_total = po["total"]
            invoice_total = invoice_data.get("total", 0)
            
            price_variance = ((invoice_total - po_total) / po_total) * 100 if po_total > 0 else 0
            
            # Check quantity match
            po_qty = po["qty"]
            grn_qty = grn["received_qty"]
            invoice_qty = invoice_data.get("qty", [])
            
            qty_match = po_qty == grn_qty == invoice_qty
            
            result = {
                "match_status": "matched" if abs(price_variance) < 0.01 and qty_match else "exception",
                "po_total": po_total,
                "grn_received": grn_qty,
                "invoice_total": invoice_total,
                "price_variance_pct": round(price_variance, 2),
                "quantity_match": qty_match,
                "grn_quality_status": grn["quality_status"],
                "discrepancies": grn.get("discrepancies")
            }
            
            logger.info(f"3-way match completed for PO {po_id}: {result['match_status']}")
            return result
            
        except Exception as e:
            logger.error(f"Error in 3-way match: {str(e)}")
            return {"error": str(e)}
    
    def apply_tolerance(self, variance_pct: float, category: str = "price_variance") -> Dict[str, Any]:
        """
        Check if variance is within policy tolerance
        
        Args:
            variance_pct: Variance percentage
            category: Policy category
            
        Returns:
            Tolerance check result
        """
        try:
            with get_db_context() as db:
                query = text("""
                    SELECT tolerance_pct, max_auto_approve, escalation_threshold
                    FROM policy_rules
                    WHERE category = :category AND active = true
                """)
                result = db.execute(query, {"category": category}).fetchone()
                
                if result:
                    tolerance_pct = float(result[0])
                    max_auto_approve = float(result[1])
                    escalation_threshold = float(result[2])
                    
                    within_tolerance = abs(variance_pct) <= tolerance_pct
                    
                    return {
                        "within_tolerance": within_tolerance,
                        "tolerance_pct": tolerance_pct,
                        "variance_pct": variance_pct,
                        "max_auto_approve": max_auto_approve,
                        "escalation_threshold": escalation_threshold,
                        "action": "approve" if within_tolerance else "review"
                    }
                else:
                    return {"error": "Policy rule not found"}
                    
        except Exception as e:
            logger.error(f"Error applying tolerance: {str(e)}")
            return {"error": str(e)}
    
    def post_invoice(self, invoice_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Post approved invoice to ERP
        
        Args:
            invoice_data: Invoice data dictionary
            
        Returns:
            Result of posting operation
        """
        try:
            with get_db_context() as db:
                query = text("""
                    INSERT INTO invoices
                    (invoice_id, vendor_id, po_id, grn_id, line_items, total,
                     invoice_date, due_date, status, exception_type, agent_decision, file_path)
                    VALUES
                    (:invoice_id, :vendor_id, :po_id, :grn_id, :line_items, :total,
                     :invoice_date, :due_date, :status, :exception_type, :agent_decision, :file_path)
                    RETURNING id
                """)
                
                result = db.execute(query, {
                    "invoice_id": invoice_data.get("invoice_number"),
                    "vendor_id": invoice_data.get("vendor_id"),
                    "po_id": invoice_data.get("po_id"),
                    "grn_id": invoice_data.get("grn_id"),
                    "line_items": json.dumps(invoice_data.get("line_items", [])),
                    "total": invoice_data.get("total"),
                    "invoice_date": invoice_data.get("invoice_date"),
                    "due_date": invoice_data.get("due_date"),
                    "status": invoice_data.get("status", "approved"),
                    "exception_type": invoice_data.get("exception_type"),
                    "agent_decision": invoice_data.get("agent_decision"),
                    "file_path": invoice_data.get("file_path")
                })
                
                id = result.fetchone()[0]
                db.commit()
                
                logger.info(f"Invoice posted to ERP: {id}")
                return {
                    "success": True,
                    "id": id,
                    "message": "Invoice posted successfully"
                }
                
        except Exception as e:
            logger.error(f"Error posting invoice: {str(e)}")
            return {"error": str(e)}
    
    def update_invoice_parsed_data(
        self,
        id: int,
        invoice_number: str,
        vendor_id: Optional[int],
        line_items: list,
        total: float,
        invoice_date: Optional[str] = None,
        due_date: Optional[str] = None,
        exception_reason: Optional[str] = None,
        action_required: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update invoice with parsed data (called after parsing, before final decision)
        
        Args:
            id: Invoice record ID
            invoice_number: Parsed invoice number
            vendor_id: Matched vendor ID (can be None if not found)
            line_items: Parsed line items
            total: Invoice total
            invoice_date: Invoice date
            due_date: Due date
            exception_reason: Detailed exception reason
            action_required: Required actions to resolve
            
        Returns:
            Update result
        """
        try:
            with get_db_context() as db:
                query = text("""
                    UPDATE invoices
                    SET invoice_id = :invoice_number,
                        vendor_id = :vendor_id,
                        line_items = :line_items,
                        total = :total,
                        invoice_date = :invoice_date,
                        due_date = :due_date,
                        exception_reason = :exception_reason,
                        action_required = :action_required,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                """)
                
                db.execute(query, {
                    "id": id,
                    "invoice_number": invoice_number,
                    "vendor_id": vendor_id,
                    "line_items": json.dumps(line_items),
                    "total": total,
                    "invoice_date": invoice_date,
                    "due_date": due_date,
                    "exception_reason": exception_reason,
                    "action_required": action_required
                })
                db.commit()
                
                logger.info(f"Invoice {id} updated with parsed data")
                return {
                    "success": True,
                    "message": "Invoice data updated"
                }
                
        except Exception as e:
            logger.error(f"Error updating invoice parsed data: {str(e)}")
            return {"error": str(e)}
    
    def update_invoice_status(self, id: int, status: str, resolution: Optional[str] = None) -> Dict[str, Any]:
        """
        Update invoice status
        
        Args:
            id: Invoice record ID
            status: New status
            resolution: Resolution notes
            
        Returns:
            Update result
        """
        try:
            with get_db_context() as db:
                query = text("""
                    UPDATE invoices
                    SET status = :status, resolution = :resolution, updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                """)
                
                db.execute(query, {
                    "id": id,
                    "status": status,
                    "resolution": resolution
                })
                db.commit()
                
                logger.info(f"Invoice {id} status updated to {status}")
                return {"success": True, "message": "Status updated"}
                
        except Exception as e:
            logger.error(f"Error updating invoice status: {str(e)}")
    
    def update_invoice_complete(
        self,
        id: int,
        invoice_number: str,
        vendor_id: Optional[int],
        po_id: Optional[int],
        grn_id: Optional[int],
        line_items: list,
        total: float,
        invoice_date: Optional[str],
        due_date: Optional[str],
        status: str,
        exception_type: Optional[str],
        agent_decision: str,
        exception_reason: Optional[str] = None,
        action_required: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Update invoice record with complete data after processing
        
        Args:
            id: Invoice record ID
            invoice_number: Invoice number from PDF
            vendor_id: Vendor ID
            po_id: Purchase order ID
            grn_id: Goods receipt note ID
            line_items: Invoice line items
            total: Invoice total
            invoice_date: Invoice date
            due_date: Due date
            status: Invoice status
            exception_type: Exception type if any
            agent_decision: Agent's decision
            exception_reason: Detailed exception reason
            action_required: Required actions to resolve
            
        Returns:
            Update result
        """
        try:
            with get_db_context() as db:
                query = text("""
                    UPDATE invoices
                    SET invoice_id = :invoice_id,
                        vendor_id = :vendor_id,
                        po_id = :po_id,
                        grn_id = :grn_id,
                        line_items = :line_items,
                        total = :total,
                        invoice_date = :invoice_date,
                        due_date = :due_date,
                        status = :status,
                        exception_type = :exception_type,
                        agent_decision = :agent_decision,
                        exception_reason = :exception_reason,
                        action_required = :action_required,
                        updated_at = CURRENT_TIMESTAMP
                    WHERE id = :id
                """)
                
                db.execute(query, {
                    "id": id,
                    "invoice_id": invoice_number,
                    "vendor_id": vendor_id,
                    "po_id": po_id,
                    "grn_id": grn_id,
                    "line_items": json.dumps(line_items),
                    "total": total,
                    "invoice_date": invoice_date,
                    "due_date": due_date,
                    "status": status,
                    "exception_type": exception_type,
                    "agent_decision": agent_decision,
                    "exception_reason": exception_reason,
                    "action_required": action_required
                })
                db.commit()
                
                logger.info(f"Invoice {id} updated with complete data")
                return {
                    "success": True,
                    "message": "Invoice updated successfully"
                }
                
        except Exception as e:
            logger.error(f"Error updating invoice: {str(e)}")
            return {"error": str(e)}


# Singleton instance
erp_mcp = ERPMCPServer()

# Made with Bob
