"""
Exception Classifier Agent - Classifies exceptions and scores severity
"""
from typing import Dict, Any, Optional
from loguru import logger
from mcp_servers.policy_mcp import policy_mcp
from mcp_servers.audit_mcp import audit_mcp


class ExceptionClassifierAgent:
    """
    Agent responsible for classifying exceptions and determining severity
    """
    
    def __init__(self):
        self.name = "classifier_agent"
        logger.info("Exception Classifier Agent initialized")
    
    def classify_exception(
        self,
        match_result: Dict[str, Any],
        invoice_data: Dict[str, Any],
        invoice_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Main method to classify exception and determine action
        
        Args:
            match_result: Result from ERP matching
            invoice_data: Invoice data
            invoice_id: Invoice ID for audit logging
            
        Returns:
            Classification result with recommended action
        """
        try:
            logger.info(f"Starting exception classification")
            
            # Determine exception type - ensure it's never None
            exception_type = match_result.get("exception_type") or "unknown"
            
            # Score severity
            severity = self.score_severity(
                exception_type=exception_type,
                match_result=match_result,
                invoice_data=invoice_data
            )
            
            # Check policy
            policy_check = self.check_policy(
                exception_type=exception_type,
                severity=severity,
                amount=invoice_data.get("total", 0),
                vendor_risk_score=match_result.get("vendor", {}).get("risk_score", 0)
            )
            
            # Recommend action
            action = self.recommend_action(
                exception_type=exception_type,
                severity=severity,
                policy_check=policy_check,
                match_result=match_result
            )
            
            result = {
                "exception_type": exception_type,
                "severity": severity["level"],
                "severity_score": severity["score"],
                "policy_check": policy_check,
                "recommended_action": action["action"],
                "reasoning": action["reasoning"],
                "requires_human": action["requires_human"],
                "auto_approvable": action["auto_approvable"]
            }
            
            # Log classification
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="exception_classified",
                    reasoning=f"Exception: {exception_type}, Severity: {severity['level']}, Action: {action['action']}",
                    outcome=action["action"],
                    metadata=result
                )
            
            logger.info(f"Exception classified: {exception_type} - {severity['level']} - {action['action']}")
            return result
            
        except Exception as e:
            logger.error(f"Error classifying exception: {str(e)}")
            
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="classification_failed",
                    reasoning=f"Failed to classify exception: {str(e)}",
                    outcome="error"
                )
            
            return {"error": str(e)}
    
    def score_severity(
        self,
        exception_type: str,
        match_result: Dict[str, Any],
        invoice_data: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Score the severity of the exception
        
        Args:
            exception_type: Type of exception
            match_result: Match result data
            invoice_data: Invoice data
            
        Returns:
            Severity score and level
        """
        try:
            score = 0
            factors = []
            
            # Base severity by exception type
            severity_map = {
                "blocked_vendor": 90,
                "duplicate_invoice": 80,
                "missing_po": 70,
                "missing_grn": 60,
                "quantity_mismatch": 50,
                "price_variance": 40,
                "missing_po_reference": 30
            }
            
            base_score = severity_map.get(exception_type, 50)
            score += base_score
            factors.append(f"Base severity for {exception_type}: {base_score}")
            
            # Adjust for amount
            amount = invoice_data.get("total", 0)
            if amount > 500000:
                score += 20
                factors.append(f"High amount (₹{amount:,.2f}): +20")
            elif amount > 100000:
                score += 10
                factors.append(f"Medium amount (₹{amount:,.2f}): +10")
            
            # Adjust for price variance
            if exception_type == "price_variance":
                variance_pct = abs(match_result.get("price_variance_pct", 0))
                if variance_pct > 10:
                    score += 20
                    factors.append(f"High variance ({variance_pct:.2f}%): +20")
                elif variance_pct > 5:
                    score += 10
                    factors.append(f"Medium variance ({variance_pct:.2f}%): +10")
            
            # Adjust for vendor risk
            vendor_risk = match_result.get("vendor", {}).get("risk_score", 0)
            if vendor_risk > 70:
                score += 15
                factors.append(f"High vendor risk ({vendor_risk}): +15")
            elif vendor_risk > 40:
                score += 5
                factors.append(f"Medium vendor risk ({vendor_risk}): +5")
            
            # Adjust for GRN quality issues
            if match_result.get("grn", {}).get("quality_status") == "failed":
                score += 25
                factors.append("GRN quality failed: +25")
            elif match_result.get("grn", {}).get("quality_status") == "partial":
                score += 15
                factors.append("GRN quality partial: +15")
            
            # Cap score at 100
            score = min(score, 100)
            
            # Determine level
            if score >= 80:
                level = "critical"
            elif score >= 60:
                level = "high"
            elif score >= 40:
                level = "medium"
            else:
                level = "low"
            
            return {
                "score": score,
                "level": level,
                "factors": factors
            }
            
        except Exception as e:
            logger.error(f"Error scoring severity: {str(e)}")
            return {
                "score": 50,
                "level": "medium",
                "factors": ["Error in scoring, defaulted to medium"]
            }
    
    def check_policy(
        self,
        exception_type: str,
        severity: Dict[str, Any],
        amount: float,
        vendor_risk_score: int
    ) -> Dict[str, Any]:
        """
        Check policy rules for the exception
        
        Args:
            exception_type: Type of exception
            severity: Severity assessment
            amount: Invoice amount
            vendor_risk_score: Vendor risk score
            
        Returns:
            Policy check result
        """
        try:
            # Get relevant policy
            policy = policy_mcp.get_policy_rule(exception_type)
            
            if "error" in policy:
                # Try to get general policy
                policy = policy_mcp.get_policy_rule("three_way_match")
            
            if "error" in policy:
                return {
                    "policy_found": False,
                    "action": "escalate",
                    "reason": "No applicable policy found"
                }
            
            # Check auto-approve eligibility
            eligibility = policy_mcp.check_auto_approve_eligibility(
                amount=amount,
                exception_type=exception_type,
                vendor_risk_score=vendor_risk_score
            )
            
            # Get approval chain if needed
            approval_chain = None
            if not eligibility.get("eligible", False):
                chain_result = policy_mcp.get_approval_chain(exception_type, amount)
                approval_chain = chain_result.get("approval_chain", ["manager"])
            
            return {
                "policy_found": True,
                "policy": policy,
                "auto_approve_eligible": eligibility.get("eligible", False),
                "eligibility_reason": eligibility.get("reason", ""),
                "approval_chain": approval_chain,
                "requires_approval": eligibility.get("requires_approval", True)
            }
            
        except Exception as e:
            logger.error(f"Error checking policy: {str(e)}")
            return {
                "policy_found": False,
                "error": str(e)
            }
    
    def recommend_action(
        self,
        exception_type: str,
        severity: Dict[str, Any],
        policy_check: Dict[str, Any],
        match_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Recommend action based on classification
        
        Args:
            exception_type: Type of exception
            severity: Severity assessment
            policy_check: Policy check result
            match_result: Match result data
            
        Returns:
            Recommended action
        """
        try:
            severity_level = severity["level"]
            severity_score = severity["score"]
            
            # Critical severity - always escalate
            if severity_level == "critical":
                return {
                    "action": "escalate",
                    "reasoning": f"Critical severity (score: {severity_score}) requires human review",
                    "requires_human": True,
                    "auto_approvable": False,
                    "escalation_level": "director"
                }
            
            # Blocked vendor - always escalate
            if exception_type == "blocked_vendor":
                return {
                    "action": "escalate",
                    "reasoning": "Vendor is blocked in system",
                    "requires_human": True,
                    "auto_approvable": False,
                    "escalation_level": "director"
                }
            
            # Check if within tolerance
            tolerance_check = match_result.get("tolerance_check", {})
            if tolerance_check.get("within_tolerance"):
                if policy_check.get("auto_approve_eligible"):
                    return {
                        "action": "approve",
                        "reasoning": f"Variance within tolerance ({tolerance_check.get('variance_pct', 0):.2f}%) and meets auto-approve criteria",
                        "requires_human": False,
                        "auto_approvable": True
                    }
                else:
                    return {
                        "action": "review",
                        "reasoning": f"Within tolerance but requires approval: {policy_check.get('eligibility_reason')}",
                        "requires_human": True,
                        "auto_approvable": False,
                        "approval_chain": policy_check.get("approval_chain")
                    }
            
            # High severity - escalate
            if severity_level == "high":
                return {
                    "action": "escalate",
                    "reasoning": f"High severity (score: {severity_score}) requires escalation",
                    "requires_human": True,
                    "auto_approvable": False,
                    "escalation_level": "manager",
                    "approval_chain": policy_check.get("approval_chain")
                }
            
            # Medium severity - contact supplier
            if severity_level == "medium":
                return {
                    "action": "contact_supplier",
                    "reasoning": f"Medium severity exception - contact supplier for clarification",
                    "requires_human": False,
                    "auto_approvable": False,
                    "next_step": "await_supplier_response"
                }
            
            # Low severity - review
            return {
                "action": "review",
                "reasoning": f"Low severity (score: {severity_score}) - standard review process",
                "requires_human": True,
                "auto_approvable": False,
                "approval_chain": policy_check.get("approval_chain", ["manager"])
            }
            
        except Exception as e:
            logger.error(f"Error recommending action: {str(e)}")
            return {
                "action": "escalate",
                "reasoning": f"Error in recommendation: {str(e)}",
                "requires_human": True,
                "auto_approvable": False
            }
    
    def create_exception_queue_entry(
        self,
        invoice_id: int,
        exception_type: str,
        severity: str,
        classification_result: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Create entry in exception queue
        
        Args:
            invoice_id: Invoice ID
            exception_type: Type of exception
            severity: Severity level
            classification_result: Classification result
            
        Returns:
            Queue entry result
        """
        try:
            from sqlalchemy import text
            from db.database import get_db_context
            from datetime import datetime, timedelta
            
            # Calculate SLA deadline based on severity
            sla_hours = {
                "critical": 4,
                "high": 24,
                "medium": 48,
                "low": 72
            }
            
            hours = sla_hours.get(severity, 48)
            sla_deadline = datetime.now() + timedelta(hours=hours)
            
            # Determine assignee based on action
            action = classification_result.get("recommended_action")
            if action == "escalate":
                assigned_to = classification_result.get("escalation_level", "manager")
            else:
                assigned_to = "AP Manager"
            
            with get_db_context() as db:
                query = text("""
                    INSERT INTO exception_queue 
                    (invoice_id, exception_type, severity, assigned_to, status, sla_deadline)
                    VALUES 
                    (:invoice_id, :exception_type, :severity, :assigned_to, 'open', :sla_deadline)
                    RETURNING queue_id
                """)
                
                result = db.execute(query, {
                    "invoice_id": invoice_id,
                    "exception_type": exception_type,
                    "severity": severity,
                    "assigned_to": assigned_to,
                    "sla_deadline": sla_deadline
                })
                
                queue_id = result.fetchone()[0]
                db.commit()
                
                logger.info(f"Exception queue entry created: {queue_id}")
                return {
                    "success": True,
                    "queue_id": queue_id,
                    "sla_deadline": sla_deadline.isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error creating queue entry: {str(e)}")
            return {"error": str(e)}


# Singleton instance
classifier_agent = ExceptionClassifierAgent()

# Made with Bob
