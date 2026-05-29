"""
LangGraph Orchestrator - Main orchestration agent that coordinates all sub-agents
"""
from typing import Dict, Any, TypedDict, Annotated, Sequence
from langgraph.graph import StateGraph, END
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
import operator
from loguru import logger

from agents.parser_agent import parser_agent
from agents.erp_agent import erp_agent
from agents.classifier_agent import classifier_agent
from agents.resolution_agent import resolution_agent
from mcp_servers.audit_mcp import audit_mcp


class AgentState(TypedDict):
    """State object for the agent workflow"""
    messages: Annotated[Sequence[BaseMessage], operator.add]
    invoice_file_path: str
    invoice_id: int
    invoice_data: Dict[str, Any]
    parse_result: Dict[str, Any]
    match_result: Dict[str, Any]
    classification_result: Dict[str, Any]
    resolution_result: Dict[str, Any]
    final_decision: str
    error: str
    next_step: str


class P2POrchestrator:
    """
    Main orchestrator agent that coordinates the P2P workflow
    """
    
    def __init__(self):
        self.name = "orchestrator"
        self.workflow = self._build_workflow()
        logger.info("P2P Orchestrator initialized")
    
    def _build_workflow(self) -> StateGraph:
        """
        Build the LangGraph workflow
        
        Returns:
            Compiled workflow graph
        """
        # Create the graph
        workflow = StateGraph(AgentState)
        
        # Add nodes for each agent
        workflow.add_node("parse_invoice", self.parse_invoice_node)
        workflow.add_node("match_erp", self.match_erp_node)
        workflow.add_node("classify_exception", self.classify_exception_node)
        workflow.add_node("resolve", self.resolve_node)
        workflow.add_node("finalize", self.finalize_node)
        
        # Define the workflow edges
        workflow.set_entry_point("parse_invoice")
        
        # Parse -> Match (always)
        workflow.add_edge("parse_invoice", "match_erp")
        
        # Match -> Conditional routing based on auto-approval
        workflow.add_conditional_edges(
            "match_erp",
            self.should_classify,
            {
                "classify": "classify_exception",
                "finalize": "finalize"
            }
        )
        
        # Classify -> Resolve (always)
        workflow.add_edge("classify_exception", "resolve")
        
        # Resolve -> Finalize (always)
        workflow.add_edge("resolve", "finalize")
        
        # Finalize -> END
        workflow.add_edge("finalize", END)
        
        return workflow.compile()
    
    def parse_invoice_node(self, state: AgentState) -> AgentState:
        """
        Node: Parse invoice document
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state
        """
        try:
            logger.info(f"[Orchestrator] Starting invoice parsing")
            
            # Log orchestrator action
            audit_mcp.log_action(
                id=state.get("invoice_id"),
                agent_name=self.name,
                action="invoice_received",
                reasoning="New invoice uploaded, starting processing pipeline",
                outcome="started"
            )
            
            # Call parser agent
            parse_result = parser_agent.extract_invoice(
                file_path=state["invoice_file_path"],
                invoice_id=state.get("invoice_id")
            )
            
            # Check if parsing failed or duplicate detected
            if "error" in parse_result:
                error_type = parse_result.get("error")
                
                # Handle duplicate invoice specially
                if error_type == "duplicate_invoice":
                    state["error"] = "duplicate_invoice"
                    state["final_decision"] = "rejected"
                    state["exception_type"] = "duplicate_invoice"
                    state["exception_reason"] = parse_result.get("exception_reason")
                    state["action_required"] = parse_result.get("action_required")
                    
                    # Update invoice with duplicate info (don't set invoice_number to avoid unique constraint violation)
                    from mcp_servers.erp_mcp import erp_mcp
                    from mcp_servers.email_mcp import email_mcp
                    from sqlalchemy import text
                    from db.database import get_db_context
                    
                    duplicate_info = parse_result.get("duplicate_info", {})
                    invoice_data = parse_result.get("invoice_data", {})
                    
                    # Update invoice with all extracted data
                    with get_db_context() as db:
                        query = text("""
                            UPDATE invoices
                            SET status = :status,
                                exception_type = :exception_type,
                                agent_decision = :agent_decision,
                                exception_reason = :exception_reason,
                                action_required = :action_required,
                                invoice_number = :invoice_number,
                                vendor_name = :vendor_name,
                                total = :total,
                                invoice_date = :invoice_date,
                                updated_at = CURRENT_TIMESTAMP
                            WHERE id = :id
                        """)
                        
                        db.execute(query, {
                            "id": state.get("invoice_id"),
                            "status": "rejected",
                            "exception_type": "duplicate_invoice",
                            "agent_decision": f"Rejected: Duplicate of invoice ID {duplicate_info.get('existing_id')}",
                            "exception_reason": parse_result.get("exception_reason"),
                            "action_required": parse_result.get("action_required"),
                            "invoice_number": invoice_data.get("invoice_number"),
                            "vendor_name": invoice_data.get("vendor_name"),
                            "total": invoice_data.get("total", 0.0),
                            "invoice_date": invoice_data.get("invoice_date")
                        })
                        db.commit()
                        
                        # Get vendor email for notification
                        vendor_query = text("""
                            SELECT email, name FROM vendors WHERE name = :vendor_name LIMIT 1
                        """)
                        vendor_result = db.execute(vendor_query, {"vendor_name": invoice_data.get("vendor_name", "")}).fetchone()
                    
                    # Send rejection email to vendor
                    if vendor_result and vendor_result[0]:
                        vendor_email = vendor_result[0]
                        vendor_name = vendor_result[1]
                        
                        logger.info(f"Sending duplicate rejection email to vendor: {vendor_name}")
                        
                        email_message = f"""Your invoice has been rejected as it is a duplicate submission.

Reason: {parse_result.get('exception_reason')}

The original invoice is already in our system. Please do not resubmit this invoice.

If you believe this is an error, please contact us for clarification.

Thank you for your understanding."""
                        
                        # Draft and send email
                        email_draft = email_mcp.draft_status_update_email(
                            invoice_data=invoice_data,
                            vendor_email=vendor_email,
                            vendor_name=vendor_name,
                            status="rejected",
                            message=email_message
                        )
                        
                        # Update subject to indicate duplicate
                        email_draft["subject"] = f"Invoice {invoice_data.get('invoice_number')} - REJECTED (Duplicate)"
                        
                        # Send email
                        email_result = email_mcp.send_email(
                            to_email=email_draft["to"],
                            subject=email_draft["subject"],
                            body=email_draft["body"],
                            invoice_id=state.get("invoice_id"),
                            vendor_id=duplicate_info.get("existing_id", 0)
                        )
                        
                        if "error" in email_result:
                            logger.warning(f"Failed to send duplicate rejection email: {email_result['error']}")
                        else:
                            logger.info(f"✓ Duplicate rejection email sent to {vendor_email}")
                    
                    state["messages"].append(
                        AIMessage(content=f"Duplicate invoice detected: {parse_result.get('exception_reason')}")
                    )
                    
                    logger.warning(f"[Orchestrator] Duplicate invoice rejected")
                    return state
                else:
                    # Other parsing errors
                    state["error"] = error_type
                    state["final_decision"] = "error"
                    state["messages"].append(
                        AIMessage(content=f"Parsing failed: {error_type}")
                    )
                    return state
            
            # Update state with successful parse
            state["parse_result"] = parse_result
            state["invoice_data"] = parse_result.get("invoice_data", {})
            state["messages"].append(
                AIMessage(content=f"Invoice parsed successfully. Confidence: {parse_result.get('confidence', 0)*100:.1f}%")
            )
            
    
            logger.info(f"[Orchestrator] Parsing completed")
            return state
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error in parse node: {str(e)}")
            state["error"] = str(e)
            state["final_decision"] = "error"
            return state
    
    def should_classify(self, state: AgentState) -> str:
        """
        Determine if exception classification is needed
        
        Args:
            state: Current agent state
            
        Returns:
            "classify" if classification needed, "finalize" if auto-approved
        """
        match_result = state.get("match_result", {})
        
        # If auto-approved, skip classification and go directly to finalize
        if match_result.get("auto_approved"):
            logger.info("[Orchestrator] Invoice auto-approved, skipping classification")
            state["final_decision"] = "approved"
            return "finalize"
        
        # If there's an exception, classify it
        if match_result.get("exception_type"):
            logger.info("[Orchestrator] Exception detected, proceeding to classification")
            return "classify"
        
        # Default: classify
        return "classify"
    
    def match_erp_node(self, state: AgentState) -> AgentState:
        """
        Node: Match invoice with ERP data
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state
        """
        try:
            logger.info(f"[Orchestrator] Starting ERP matching")
            
            # Call ERP matcher agent
            match_result = erp_agent.match_invoice(
                invoice_data=state["invoice_data"],
                invoice_id=state.get("invoice_id")
            )
            
            if "error" in match_result:
                state["error"] = match_result["error"]
                state["final_decision"] = "error"
                state["messages"].append(
                    AIMessage(content=f"ERP matching failed: {match_result['error']}")
                )
                return state
            
            # Update state
            state["match_result"] = match_result
            
            # Update invoice record with parsed data (regardless of match result)
            from mcp_servers.erp_mcp import erp_mcp
            invoice_data = state["invoice_data"]
            vendor = match_result.get("vendor", {})
            
            update_result = erp_mcp.update_invoice_parsed_data(
                id=state.get("invoice_id"),
                invoice_number=invoice_data.get("invoice_number", "UNKNOWN"),
                vendor_id=vendor.get("vendor_id") if vendor else None,
                line_items=invoice_data.get("line_items", []),
                total=invoice_data.get("total", 0.0),
                invoice_date=invoice_data.get("invoice_date"),
                due_date=invoice_data.get("due_date"),
                exception_reason=match_result.get("exception_reason"),
                action_required=match_result.get("action_required")
            )
            
            if "error" in update_result:
                logger.warning(f"Failed to update invoice data: {update_result['error']}")
            else:
                logger.info(f"✓ Invoice data updated in database")
            
            match_status = match_result.get("match_status", "unknown")
            exception_type = match_result.get("exception_type", "none")
            
            state["messages"].append(
                AIMessage(content=f"ERP matching completed. Status: {match_status}, Exception: {exception_type}")
            )
            
            logger.info(f"[Orchestrator] ERP matching completed: {match_status}")
            return state
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error in match node: {str(e)}")
            state["error"] = str(e)
            state["final_decision"] = "error"
            return state
    
    def classify_exception_node(self, state: AgentState) -> AgentState:
        """
        Node: Classify exception and determine action
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state
        """
        try:
            logger.info(f"[Orchestrator] Starting exception classification")
            
            # Call classifier agent
            classification_result = classifier_agent.classify_exception(
                match_result=state["match_result"],
                invoice_data=state["invoice_data"],
                invoice_id=state.get("invoice_id")
            )
            
            if "error" in classification_result:
                state["error"] = classification_result["error"]
                state["final_decision"] = "error"
                state["messages"].append(
                    AIMessage(content=f"Classification failed: {classification_result['error']}")
                )
                return state
            
            # Update state
            state["classification_result"] = classification_result
            
            severity = classification_result.get("severity", "unknown")
            action = classification_result.get("recommended_action", "unknown")
            
            state["messages"].append(
                AIMessage(content=f"Exception classified. Severity: {severity}, Recommended action: {action}")
            )
            
            # Create exception queue entry if needed
            if classification_result.get("requires_human"):
                queue_result = classifier_agent.create_exception_queue_entry(
                    invoice_id=state.get("invoice_id"),
                    exception_type=classification_result.get("exception_type"),
                    severity=severity,
                    classification_result=classification_result
                )
                
                if "error" not in queue_result:
                    state["messages"].append(
                        AIMessage(content=f"Exception queued for review. Queue ID: {queue_result.get('queue_id')}")
                    )
            
            logger.info(f"[Orchestrator] Classification completed: {severity} - {action}")
            return state
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error in classify node: {str(e)}")
            state["error"] = str(e)
            state["final_decision"] = "error"
            return state
    
    def resolve_node(self, state: AgentState) -> AgentState:
        """
        Node: Execute resolution action
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state
        """
        try:
            logger.info(f"[Orchestrator] Starting resolution")
            
            action = state["classification_result"].get("recommended_action", "review")
            
            # Call resolution agent
            resolution_result = resolution_agent.execute_resolution(
                action=action,
                invoice_data=state["invoice_data"],
                classification_result=state["classification_result"],
                match_result=state["match_result"],
                invoice_id=state.get("invoice_id")
            )
            
            if "error" in resolution_result:
                state["error"] = resolution_result["error"]
                state["final_decision"] = "error"
                state["messages"].append(
                    AIMessage(content=f"Resolution failed: {resolution_result['error']}")
                )
                return state
            
            # Update state
            state["resolution_result"] = resolution_result
            state["final_decision"] = resolution_result.get("action", "unknown")
            
            state["messages"].append(
                AIMessage(content=f"Resolution executed: {resolution_result.get('action')}. {resolution_result.get('message', '')}")
            )
            
            logger.info(f"[Orchestrator] Resolution completed: {resolution_result.get('action')}")
            return state
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error in resolve node: {str(e)}")
            state["error"] = str(e)
            state["final_decision"] = "error"
            return state
    
    def finalize_node(self, state: AgentState) -> AgentState:
        """
        Node: Finalize processing and log results
        
        Args:
            state: Current agent state
            
        Returns:
            Updated state
        """
        try:
            logger.info(f"[Orchestrator] Finalizing processing")
            
            # Determine final decision based on state
            from mcp_servers.erp_mcp import erp_mcp
            invoice_id = state.get("invoice_id")
            match_result = state.get("match_result", {})
            resolution_result = state.get("resolution_result", {})
            
            # Determine final decision
            exception_type = match_result.get("exception_type")
            
            if state.get("error"):
                final_decision = "error"
                status = "on_hold"
                resolution = state.get("error", "Processing error")
            elif exception_type == "blocked_vendor":
                # Blocked vendor - reject immediately
                final_decision = "rejected"
                status = "rejected"
                resolution = match_result.get("exception_reason", "Vendor is blocked in the system")
            elif match_result.get("auto_approved"):
                # Auto-approved by ERP agent
                final_decision = "approved"
                status = "approved"
                resolution = match_result.get("approval_reason", "Auto-approved by system")
            elif resolution_result.get("action") == "approved":
                # Approved by resolution agent
                final_decision = "approved"
                status = "approved"
                resolution = resolution_result.get("message", "Approved")
            elif resolution_result.get("action") == "rejected":
                # Rejected by resolution agent
                final_decision = "rejected"
                status = "rejected"
                resolution = resolution_result.get("message", "Rejected")
            elif resolution_result.get("action") == "escalated":
                # Escalated to manager
                final_decision = "escalated"
                status = "on_hold"
                resolution = resolution_result.get("message", "Escalated to manager")
            else:
                # Default
                final_decision = "pending"
                status = "pending"
                resolution = "Processing completed"
            
            # Update state with final decision
            state["final_decision"] = final_decision
            
            # Update invoice status in database
            if invoice_id:
                update_result = erp_mcp.update_invoice_status(
                    id=invoice_id,
                    status=status,
                    resolution=resolution
                )
                
                if "error" not in update_result:
                    logger.info(f"✓ Invoice {invoice_id} status updated to: {status}")
                else:
                    logger.warning(f"Failed to update invoice status: {update_result.get('error')}")
                
                # Send email notification to vendor for all final statuses
                if final_decision in ["approved", "rejected", "escalated"] or status == "on_hold":
                    from mcp_servers.email_mcp import email_mcp
                    vendor = match_result.get("vendor", {})
                    invoice_data = state.get("invoice_data", {})
                    
                    if vendor.get("email"):
                        # Capitalize status for display
                        status_display = status.replace('_', ' ').title()
                        
                        if final_decision == "approved":
                            logger.info(f"Sending approval confirmation email to vendor: {vendor.get('name')}")
                            
                            email_message = f"""Your invoice has been approved and processed successfully.

The payment will be processed according to the agreed payment terms.

Thank you for your business!"""
                            
                        elif final_decision == "rejected":
                            logger.info(f"Sending rejection notification email to vendor: {vendor.get('name')}")
                            
                            email_message = f"""Your invoice has been rejected and cannot be processed.

Reason: {resolution}

Please review the rejection reason and contact us if you have any questions.

Thank you for your understanding."""
                            
                        elif status == "on_hold" or final_decision == "escalated":
                            logger.info(f"Sending on-hold notification email to vendor: {vendor.get('name')}")
                            
                            email_message = f"""Your invoice is currently on hold and requires additional review.

Reason: {resolution}

Our team is reviewing your invoice and will get back to you shortly. No action is required from your end at this time.

We appreciate your patience."""
                        
                        # Draft email with status in subject
                        email_draft = email_mcp.draft_status_update_email(
                            invoice_data=invoice_data,
                            vendor_email=vendor.get("email"),
                            vendor_name=vendor.get("name"),
                            status=status,
                            message=email_message
                        )
                        
                        # Update subject to include status with proper capitalization
                        email_draft["subject"] = f"Invoice {invoice_data.get('invoice_number')} - {status_display.upper()}"
                        
                        # Send email
                        email_result = email_mcp.send_email(
                            to_email=email_draft["to"],
                            subject=email_draft["subject"],
                            body=email_draft["body"],
                            invoice_id=invoice_id,
                            vendor_id=vendor.get("vendor_id", 0)
                        )
                        
                        if "error" in email_result:
                            logger.warning(f"Failed to send {status} email: {email_result['error']}")
                        else:
                            logger.info(f"✓ {status_display} email sent to {vendor.get('email')}")
            
            # Log final decision
            audit_mcp.log_action(
                id=state.get("invoice_id"),
                agent_name=self.name,
                action="processing_completed",
                reasoning=f"Invoice processing completed with decision: {state['final_decision']}",
                outcome=state["final_decision"],
                metadata={
                    "parse_confidence": state.get("parse_result", {}).get("confidence"),
                    "match_status": state.get("match_result", {}).get("match_status"),
                    "exception_type": state.get("classification_result", {}).get("exception_type"),
                    "severity": state.get("classification_result", {}).get("severity")
                }
            )
            
            state["messages"].append(
                AIMessage(content=f"Processing completed. Final decision: {state['final_decision']}")
            )
            
            logger.info(f"[Orchestrator] Processing finalized: {state['final_decision']}")
            return state
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error in finalize node: {str(e)}")
            state["error"] = str(e)
            return state
    
    def process_invoice(
        self,
        invoice_file_path: str,
        invoice_id: int = None
    ) -> Dict[str, Any]:
        """
        Main entry point to process an invoice
        
        Args:
            invoice_file_path: Path to invoice PDF
            invoice_id: Invoice ID (optional)
            
        Returns:
            Processing result
        """
        try:
            logger.info(f"[Orchestrator] Starting invoice processing: {invoice_file_path}")
            
            # Initialize state
            initial_state: AgentState = {
                "messages": [HumanMessage(content=f"Process invoice: {invoice_file_path}")],
                "invoice_file_path": invoice_file_path,
                "invoice_id": invoice_id,
                "invoice_data": {},
                "parse_result": {},
                "match_result": {},
                "classification_result": {},
                "resolution_result": {},
                "final_decision": "",
                "error": "",
                "next_step": ""
            }
            
            # Run the workflow
            final_state = self.workflow.invoke(initial_state)
            
            # Prepare result
            result = {
                "success": not bool(final_state.get("error")),
                "invoice_id": invoice_id,
                "final_decision": final_state.get("final_decision"),
                "invoice_data": final_state.get("invoice_data"),
                "parse_result": final_state.get("parse_result"),
                "match_result": final_state.get("match_result"),
                "classification_result": final_state.get("classification_result"),
                "resolution_result": final_state.get("resolution_result"),
                "error": final_state.get("error"),
                "messages": [msg.content for msg in final_state.get("messages", [])]
            }
            
            logger.info(f"[Orchestrator] Processing completed: {result['final_decision']}")
            return result
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error processing invoice: {str(e)}")
            return {
                "success": False,
                "error": str(e),
                "final_decision": "error"
            }
    
    def resume_from_supplier_response(
        self,
        invoice_id: int,
        thread_id: str,
        response_body: str
    ) -> Dict[str, Any]:
        """
        Resume processing after supplier responds
        
        Args:
            invoice_id: Invoice ID
            thread_id: Email thread ID
            response_body: Supplier's response
            
        Returns:
            Processing result
        """
        try:
            logger.info(f"[Orchestrator] Resuming processing for invoice {invoice_id}")
            
            # Handle supplier response
            response_result = resolution_agent.handle_supplier_response(
                thread_id=thread_id,
                response_body=response_body,
                invoice_id=invoice_id
            )
            
            if "error" in response_result:
                return {
                    "success": False,
                    "error": response_result["error"]
                }
            
            # Log resumption
            audit_mcp.log_action(
                id=invoice_id,
                agent_name=self.name,
                action="workflow_resumed",
                reasoning="Supplier responded, workflow resumed for re-evaluation",
                outcome="resumed"
            )
            
            # In a full implementation, would re-run classification and resolution
            # For now, just return the response handling result
            return {
                "success": True,
                "message": "Supplier response processed",
                "response_result": response_result
            }
            
        except Exception as e:
            logger.error(f"[Orchestrator] Error resuming workflow: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }


# Singleton instance
orchestrator = P2POrchestrator()

# Made with Bob
