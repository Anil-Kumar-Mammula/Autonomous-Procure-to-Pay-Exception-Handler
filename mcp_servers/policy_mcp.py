"""
Policy MCP Server - Loads org-wide procurement policy rules
"""
from typing import Dict, Any, List, Optional
from sqlalchemy import text
from db.database import get_db_context
from loguru import logger


class PolicyMCPServer:
    """
    Policy MCP Server for procurement policy rules
    """
    
    def __init__(self):
        self.name = "policy_mcp"
        logger.info("Policy MCP Server initialized")
    
    def get_policy_rule(self, category: str) -> Dict[str, Any]:
        """
        Get policy rule by category
        
        Args:
            category: Policy category
            
        Returns:
            Policy rule details
        """
        try:
            with get_db_context() as db:
                query = text("""
                    SELECT rule_id, category, tolerance_pct, max_auto_approve, 
                           escalation_threshold, approval_chain, active, description
                    FROM policy_rules
                    WHERE category = :category AND active = true
                """)
                
                result = db.execute(query, {"category": category}).fetchone()
                
                if result:
                    return {
                        "rule_id": result[0],
                        "category": result[1],
                        "tolerance_pct": float(result[2]),
                        "max_auto_approve": float(result[3]),
                        "escalation_threshold": float(result[4]),
                        "approval_chain": result[5],
                        "active": result[6],
                        "description": result[7]
                    }
                else:
                    return {"error": f"Policy rule not found for category: {category}"}
                    
        except Exception as e:
            logger.error(f"Error getting policy rule: {str(e)}")
            return {"error": str(e)}
    
    def get_all_active_policies(self) -> Dict[str, Any]:
        """
        Get all active policy rules
        
        Returns:
            List of all active policies
        """
        try:
            with get_db_context() as db:
                query = text("""
                    SELECT rule_id, category, tolerance_pct, max_auto_approve, 
                           escalation_threshold, approval_chain, description
                    FROM policy_rules
                    WHERE active = true
                    ORDER BY category
                """)
                
                results = db.execute(query).fetchall()
                
                policies = []
                for row in results:
                    policies.append({
                        "rule_id": row[0],
                        "category": row[1],
                        "tolerance_pct": float(row[2]),
                        "max_auto_approve": float(row[3]),
                        "escalation_threshold": float(row[4]),
                        "approval_chain": row[5],
                        "description": row[6]
                    })
                
                return {
                    "policies": policies,
                    "count": len(policies)
                }
                
        except Exception as e:
            logger.error(f"Error getting all policies: {str(e)}")
            return {"error": str(e)}
    
    def check_auto_approve_eligibility(
        self,
        amount: float,
        exception_type: Optional[str] = None,
        vendor_risk_score: int = 0
    ) -> Dict[str, Any]:
        """
        Check if invoice is eligible for auto-approval
        
        Args:
            amount: Invoice amount
            exception_type: Type of exception (if any)
            vendor_risk_score: Vendor risk score
            
        Returns:
            Eligibility result
        """
        try:
            # If there's an exception, check specific policy
            if exception_type:
                policy = self.get_policy_rule(exception_type)
                if "error" in policy:
                    return {
                        "eligible": False,
                        "reason": "No policy found for exception type"
                    }
                
                max_auto_approve = policy["max_auto_approve"]
                
                if amount > max_auto_approve:
                    return {
                        "eligible": False,
                        "reason": f"Amount exceeds max auto-approve limit of ₹{max_auto_approve:,.2f}",
                        "requires_approval": True,
                        "approval_chain": policy["approval_chain"]
                    }
            
            # Check vendor risk policy
            risk_policy = self.get_policy_rule("vendor_risk")
            if "error" not in risk_policy:
                risk_threshold = risk_policy["tolerance_pct"]
                max_risk_amount = risk_policy["max_auto_approve"]
                
                if vendor_risk_score > risk_threshold and amount > max_risk_amount:
                    return {
                        "eligible": False,
                        "reason": f"Vendor risk score ({vendor_risk_score}) exceeds threshold with amount > ₹{max_risk_amount:,.2f}",
                        "requires_approval": True,
                        "approval_chain": risk_policy["approval_chain"]
                    }
            
            # Check three-way match policy for general approval
            match_policy = self.get_policy_rule("three_way_match")
            if "error" not in match_policy:
                if amount > match_policy["escalation_threshold"]:
                    return {
                        "eligible": False,
                        "reason": f"Amount exceeds escalation threshold of ₹{match_policy['escalation_threshold']:,.2f}",
                        "requires_approval": True,
                        "approval_chain": match_policy["approval_chain"]
                    }
            
            return {
                "eligible": True,
                "reason": "All policy checks passed",
                "requires_approval": False
            }
            
        except Exception as e:
            logger.error(f"Error checking auto-approve eligibility: {str(e)}")
            return {"error": str(e)}
    
    def get_approval_chain(self, exception_type: str, amount: float) -> Dict[str, Any]:
        """
        Get required approval chain for exception
        
        Args:
            exception_type: Type of exception
            amount: Invoice amount
            
        Returns:
            Approval chain details
        """
        try:
            policy = self.get_policy_rule(exception_type)
            
            if "error" in policy:
                # Default approval chain
                return {
                    "approval_chain": ["manager", "director"],
                    "reason": "Default approval chain (policy not found)"
                }
            
            approval_chain = policy["approval_chain"]
            escalation_threshold = policy["escalation_threshold"]
            
            # Add CFO to chain if amount exceeds escalation threshold
            if amount > escalation_threshold and "cfo" not in approval_chain:
                approval_chain = approval_chain + ["cfo"]
            
            return {
                "approval_chain": approval_chain,
                "escalation_threshold": escalation_threshold,
                "requires_cfo": amount > escalation_threshold
            }
            
        except Exception as e:
            logger.error(f"Error getting approval chain: {str(e)}")
            return {"error": str(e)}
    
    def validate_tolerance(
        self,
        variance_pct: float,
        category: str
    ) -> Dict[str, Any]:
        """
        Validate if variance is within tolerance
        
        Args:
            variance_pct: Variance percentage
            category: Policy category
            
        Returns:
            Validation result
        """
        try:
            policy = self.get_policy_rule(category)
            
            if "error" in policy:
                return {
                    "valid": False,
                    "reason": "Policy not found"
                }
            
            tolerance_pct = policy["tolerance_pct"]
            within_tolerance = abs(variance_pct) <= tolerance_pct
            
            return {
                "valid": within_tolerance,
                "variance_pct": variance_pct,
                "tolerance_pct": tolerance_pct,
                "action": "approve" if within_tolerance else "review",
                "reason": f"Variance {abs(variance_pct):.2f}% is {'within' if within_tolerance else 'outside'} tolerance of {tolerance_pct}%"
            }
            
        except Exception as e:
            logger.error(f"Error validating tolerance: {str(e)}")
            return {"error": str(e)}


# Singleton instance
policy_mcp = PolicyMCPServer()

# Made with Bob
