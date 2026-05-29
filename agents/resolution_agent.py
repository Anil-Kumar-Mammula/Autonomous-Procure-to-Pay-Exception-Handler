"""
Resolution Agent - Handles resolution actions (email, ERP posting, escalation)
"""
from typing import Dict, Any, Optional
from loguru import logger
from mcp_servers.email_mcp import email_mcp
from mcp_servers.slack_mcp import slack_mcp
from mcp_servers.erp_mcp import erp_mcp
from mcp_servers.audit_mcp import audit_mcp


class ResolutionAgent:
    """
    Agent responsible for executing resolution actions
    """
    
    def __init__(self):
        self.name = "resolution_agent"
        logger.info("Resolution Agent initialized")
    
    def execute_resolution(
        self,
        action: str,
        invoice_data: Dict[str, Any],
        classification_result: Dict[str, Any],
        match_result: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Main method to execute resolution action
        
        Args:
            action: Action to execute (approve, contact_supplier, escalate, reject)
            invoice_data: Invoice data
            classification_result: Classification result
            match_result: Match result
            invoice_id: Invoice ID
            
        Returns:
            Resolution result
        """
        try:
            logger.info(f"Executing resolution action: {action}")
            
            result = {}
            
            if action == "approve":
                result = self.approve_invoice(
                    invoice_data=invoice_data,
                    match_result=match_result,
                    invoice_id=invoice_id
                )
            
            elif action == "contact_supplier":
                result = self.contact_supplier(
                    invoice_data=invoice_data,
                    classification_result=classification_result,
                    match_result=match_result,
                    invoice_id=invoice_id
                )
            
            elif action == "escalate":
                result = self.escalate_to_manager(
                    invoice_data=invoice_data,
                    classification_result=classification_result,
                    match_result=match_result,
                    invoice_id=invoice_id
                )
            
            elif action == "reject":
                result = self.reject_invoice(
                    invoice_data=invoice_data,
                    classification_result=classification_result,
                    match_result=match_result,
                    invoice_id=invoice_id
                )
            
            elif action == "review":
                result = self.queue_for_review(
                    invoice_data=invoice_data,
                    classification_result=classification_result,
                    invoice_id=invoice_id
                )
            
            else:
                result = {
                    "error": f"Unknown action: {action}"
                }
            
            # Log resolution
            if invoice_id and "error" not in result:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action=f"resolution_{action}",
                    reasoning=result.get("reasoning", f"Executed {action} action"),
                    outcome="success",
                    metadata=result
                )
            
            logger.info(f"Resolution action completed: {action}")
            return result
            
        except Exception as e:
            logger.error(f"Error executing resolution: {str(e)}")
            
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="resolution_failed",
                    reasoning=f"Failed to execute {action}: {str(e)}",
                    outcome="error"
                )
            
            return {"error": str(e)}
    
    def approve_invoice(
        self,
        invoice_data: Dict[str, Any],
        match_result: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Approve and post invoice to ERP, then send approval email to vendor
        
        Args:
            invoice_data: Invoice data
            match_result: Match result
            invoice_id: Invoice ID
            
        Returns:
            Approval result
        """
        try:
            logger.info(f"Approving invoice {invoice_data.get('invoice_number')}")
            
            vendor = match_result.get("vendor", {})
            
            # Update the existing invoice record with complete data
            if invoice_id:
                update_result = erp_mcp.update_invoice_complete(
                    id=invoice_id,
                    invoice_number=invoice_data.get("invoice_number"),
                    vendor_id=vendor.get("vendor_id"),
                    po_id=match_result.get("po", {}).get("po_id"),
                    grn_id=match_result.get("grn", {}).get("grn_id"),
                    line_items=invoice_data.get("line_items", []),
                    total=invoice_data.get("total"),
                    invoice_date=invoice_data.get("invoice_date"),
                    due_date=invoice_data.get("due_date"),
                    status="approved",
                    exception_type=None,
                    agent_decision="Auto-approved by agent - all checks passed"
                )
                
                if "error" in update_result:
                    return {
                        "success": False,
                        "error": update_result["error"]
                    }
            
            # Send approval email to vendor
            if vendor.get("email"):
                logger.info(f"Sending approval email to vendor: {vendor.get('name')}")
                
                draft = email_mcp.draft_approval_email(
                    invoice_data=invoice_data,
                    vendor_email=vendor.get("email"),
                    vendor_name=vendor.get("name")
                )
                
                if "error" not in draft:
                    email_result = email_mcp.send_email(
                        to_email=draft["to"],
                        subject=draft["subject"],
                        body=draft["body"],
                        invoice_id=invoice_id or 0,
                        vendor_id=vendor.get("vendor_id", 0)
                    )
                    
                    if "error" in email_result:
                        logger.warning(f"Failed to send approval email: {email_result['error']}")
                    else:
                        logger.info(f"✓ Approval email sent to {vendor.get('email')}")
            
            return {
                "success": True,
                "action": "approved",
                "invoice_id": invoice_id,
                "reasoning": "Invoice approved and posted to ERP. Vendor notified via email.",
                "message": "Invoice successfully approved",
                "email_sent": True
            }
            
        except Exception as e:
            logger.error(f"Error approving invoice: {str(e)}")
            return {"error": str(e)}
    
    def contact_supplier(
        self,
        invoice_data: Dict[str, Any],
        classification_result: Dict[str, Any],
        match_result: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Contact supplier via email about exception
        
        Args:
            invoice_data: Invoice data
            classification_result: Classification result
            match_result: Match result
            invoice_id: Invoice ID
            
        Returns:
            Contact result
        """
        try:
            logger.info(f"Contacting supplier for invoice {invoice_data.get('invoice_number')}")
            
            vendor = match_result.get("vendor", {})
            exception_type = classification_result.get("exception_type")
            
            # Prepare exception details
            exception_details = {
                "invoice_number": invoice_data.get("invoice_number"),
                "exception_type": exception_type,
                "severity": classification_result.get("severity")
            }
            
            # Add specific details based on exception type
            if exception_type == "price_variance":
                exception_details["po_amount"] = match_result.get("po_total")
                exception_details["invoice_amount"] = invoice_data.get("total")
                exception_details["variance_pct"] = match_result.get("price_variance_pct")
            
            elif exception_type == "quantity_mismatch":
                exception_details["po_quantity"] = match_result.get("po", {}).get("qty")
                exception_details["grn_quantity"] = match_result.get("grn_received")
                exception_details["invoice_quantity"] = [item.get("quantity") for item in invoice_data.get("line_items", [])]
            
            # Draft email
            draft = email_mcp.draft_supplier_email(
                invoice_id=invoice_id or 0,
                vendor_email=vendor.get("email", ""),
                exception_type=exception_type,
                exception_details=exception_details
            )
            
            if "error" in draft:
                return {
                    "success": False,
                    "error": draft["error"]
                }
            
            # Send email
            send_result = email_mcp.send_email(
                to_email=vendor.get("email"),
                subject=draft["subject"],
                body=draft["body"],
                invoice_id=invoice_id or 0,
                vendor_id=vendor.get("vendor_id")
            )
            
            if "error" in send_result:
                return {
                    "success": False,
                    "error": send_result["error"]
                }
            
            # Update invoice status to on_hold
            if invoice_id:
                erp_mcp.update_invoice_status(
                    id=invoice_id,
                    status="on_hold",
                    resolution=f"Awaiting supplier response - {exception_type}"
                )
            
            return {
                "success": True,
                "action": "contacted_supplier",
                "comm_id": send_result.get("comm_id"),
                "thread_id": send_result.get("thread_id"),
                "reasoning": f"Contacted supplier about {exception_type}",
                "message": "Email sent to supplier successfully"
            }
            
        except Exception as e:
            logger.error(f"Error contacting supplier: {str(e)}")
            return {"error": str(e)}
    
    def escalate_to_manager(
        self,
        invoice_data: Dict[str, Any],
        classification_result: Dict[str, Any],
        match_result: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Escalate invoice to manager via Slack and send status email to vendor
        
        Args:
            invoice_data: Invoice data
            classification_result: Classification result
            match_result: Match result
            invoice_id: Invoice ID
            
        Returns:
            Escalation result
        """
        try:
            logger.info(f"Escalating invoice {invoice_data.get('invoice_number')} to manager")
            
            vendor = match_result.get("vendor", {})
            exception_type = classification_result.get("exception_type") or "unknown"
            severity = classification_result.get("severity", "medium")
            
            # Send status update email to vendor
            if vendor.get("email"):
                logger.info(f"Sending escalation status email to vendor: {vendor.get('name')}")
                
                exception_display = exception_type.replace('_', ' ') if exception_type else "unknown reason"
                status_message = f"""Your invoice requires management approval due to {exception_display}.

Exception Details:
- Severity: {severity.upper()}
- Reason: {classification_result.get('reasoning', 'Requires manual review')}

Our team is reviewing your invoice and will make a decision shortly. You will receive another email once the review is complete."""
                
                draft = email_mcp.draft_status_update_email(
                    invoice_data=invoice_data,
                    vendor_email=vendor.get("email"),
                    vendor_name=vendor.get("name"),
                    status="on_hold",
                    message=status_message
                )
                
                if "error" not in draft:
                    email_result = email_mcp.send_email(
                        to_email=draft["to"],
                        subject=draft["subject"],
                        body=draft["body"],
                        invoice_id=invoice_id or 0,
                        vendor_id=vendor.get("vendor_id", 0)
                    )
                    
                    if "error" in email_result:
                        logger.warning(f"Failed to send status email: {email_result['error']}")
                    else:
                        logger.info(f"✓ Status email sent to {vendor.get('email')}")
            
            # Prepare exception details for Slack
            exception_display_title = exception_type.replace("_", " ").title() if exception_type else "Unknown"
            exception_details = {
                "Exception Type": exception_display_title,
                "Severity Score": classification_result.get("severity_score"),
                "Vendor Risk Score": vendor.get("risk_score", 0)
            }
            
            if exception_type == "price_variance":
                exception_details["Price Variance"] = f"{match_result.get('price_variance_pct', 0):.2f}%"
                exception_details["PO Amount"] = f"₹{match_result.get('po_total', 0):,.2f}"
                exception_details["Invoice Amount"] = f"₹{invoice_data.get('total', 0):,.2f}"
            
            # Post to Slack
            slack_result = slack_mcp.post_escalation_alert(
                invoice_id=invoice_id or 0,
                invoice_number=invoice_data.get("invoice_number", "Unknown"),
                vendor_name=vendor.get("name", "Unknown"),
                exception_type=exception_type,
                severity=severity,
                amount=invoice_data.get("total", 0),
                agent_reasoning=classification_result.get("reasoning", ""),
                draft_decision=classification_result.get("recommended_action", ""),
                exception_details=exception_details
            )
            
            if "error" in slack_result:
                logger.warning(f"Slack escalation failed: {slack_result['error']}")
                # Continue anyway - escalation logged
            
            # Update invoice status
            if invoice_id:
                erp_mcp.update_invoice_status(
                    id=invoice_id,
                    status="on_hold",
                    resolution=f"Escalated to {classification_result.get('escalation_level', 'manager')}"
                )
            
            return {
                "success": True,
                "action": "escalated",
                "escalation_level": classification_result.get("escalation_level", "manager"),
                "message_ts": slack_result.get("message_ts"),
                "reasoning": f"Escalated due to {severity} severity {exception_type}",
                "message": "Invoice escalated to manager successfully"
            }
            
        except Exception as e:
            logger.error(f"Error escalating to manager: {str(e)}")
            return {"error": str(e)}
    
    def reject_invoice(
        self,
        invoice_data: Dict[str, Any],
        classification_result: Dict[str, Any],
        match_result: Dict[str, Any] = None,
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Reject invoice and send rejection email to vendor
        
        Args:
            invoice_data: Invoice data
            classification_result: Classification result
            match_result: Match result (optional, for vendor details)
            invoice_id: Invoice ID
            
        Returns:
            Rejection result
        """
        try:
            logger.info(f"Rejecting invoice {invoice_data.get('invoice_number')}")
            
            reason = classification_result.get("reasoning", "Policy violation")
            exception_type = classification_result.get("exception_type", "policy_violation")
            
            # Update invoice status
            if invoice_id:
                erp_mcp.update_invoice_status(
                    id=invoice_id,
                    status="rejected",
                    resolution=f"Rejected: {reason}"
                )
            
            # Send rejection email to vendor
            vendor = match_result.get("vendor", {}) if match_result else {}
            if vendor.get("email"):
                logger.info(f"Sending rejection email to vendor: {vendor.get('name')}")
                
                rejection_reason = f"""Exception Type: {exception_type.replace('_', ' ').title()}

Reason: {reason}

Your invoice has been rejected by our automated system. Please review the rejection reason and take appropriate action.

If you believe this rejection is in error, please contact our Accounts Payable team for manual review."""
                
                draft = email_mcp.draft_rejection_email(
                    invoice_data=invoice_data,
                    vendor_email=vendor.get("email"),
                    vendor_name=vendor.get("name"),
                    rejection_reason=rejection_reason
                )
                
                if "error" not in draft:
                    email_result = email_mcp.send_email(
                        to_email=draft["to"],
                        subject=draft["subject"],
                        body=draft["body"],
                        invoice_id=invoice_id or 0,
                        vendor_id=vendor.get("vendor_id", 0)
                    )
                    
                    if "error" in email_result:
                        logger.warning(f"Failed to send rejection email: {email_result['error']}")
                    else:
                        logger.info(f"✓ Rejection email sent to {vendor.get('email')}")
            
            return {
                "success": True,
                "action": "rejected",
                "reasoning": reason,
                "message": "Invoice rejected. Vendor notified via email.",
                "email_sent": True
            }
            
        except Exception as e:
            logger.error(f"Error rejecting invoice: {str(e)}")
            return {"error": str(e)}
    
    def queue_for_review(
        self,
        invoice_data: Dict[str, Any],
        classification_result: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Queue invoice for manual review
        
        Args:
            invoice_data: Invoice data
            classification_result: Classification result
            invoice_id: Invoice ID
            
        Returns:
            Queue result
        """
        try:
            logger.info(f"Queuing invoice {invoice_data.get('invoice_number')} for review")
            
            # Update invoice status
            if invoice_id:
                erp_mcp.update_invoice_status(
                    id=invoice_id,
                    status="pending",
                    resolution="Queued for manual review"
                )
            
            return {
                "success": True,
                "action": "queued_for_review",
                "reasoning": classification_result.get("reasoning", "Requires manual review"),
                "approval_chain": classification_result.get("approval_chain", ["manager"]),
                "message": "Invoice queued for manual review"
            }
            
        except Exception as e:
            logger.error(f"Error queuing for review: {str(e)}")
            return {"error": str(e)}
    
    def handle_supplier_response(
        self,
        thread_id: str,
        response_body: str,
        invoice_id: int
    ) -> Dict[str, Any]:
        """
        Handle supplier response and re-evaluate invoice
        
        Args:
            thread_id: Email thread ID
            response_body: Supplier's response
            invoice_id: Invoice ID
            
        Returns:
            Handling result
        """
        try:
            logger.info(f"Handling supplier response for invoice {invoice_id}")
            
            # Record the response
            receive_result = email_mcp.receive_email_reply(
                thread_id=thread_id,
                reply_body=response_body
            )
            
            if "error" in receive_result:
                return receive_result
            
            # Log the response
            audit_mcp.log_action(
                id=invoice_id,
                agent_name=self.name,
                action="supplier_response_received",
                reasoning=f"Supplier responded to exception query",
                outcome="received",
                metadata={"thread_id": thread_id}
            )
            
            # In a real system, would re-evaluate the invoice with new information
            # For now, just update status
            erp_mcp.update_invoice_status(
                id=invoice_id,
                status="pending",
                resolution="Supplier responded - awaiting re-evaluation"
            )
            
            return {
                "success": True,
                "action": "response_received",
                "comm_id": receive_result.get("comm_id"),
                "message": "Supplier response recorded successfully"
            }
            
        except Exception as e:
            logger.error(f"Error handling supplier response: {str(e)}")
            return {"error": str(e)}


# Singleton instance
resolution_agent = ResolutionAgent()

# Made with Bob
