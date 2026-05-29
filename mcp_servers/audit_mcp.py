"""
Audit MCP Server - Writes immutable timestamped entries for every agent action
"""
from typing import Dict, Any, Optional
from datetime import datetime
from sqlalchemy import text
from db.database import get_db_context
from loguru import logger


class AuditMCPServer:
    """
    Audit MCP Server for logging all agent actions
    """
    
    def __init__(self):
        self.name = "audit_mcp"
        logger.info("Audit MCP Server initialized")
    
    def log_action(
        self,
        id: Optional[int],
        agent_name: str,
        action: str,
        reasoning: str,
        outcome: str,
        human_override: bool = False,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Log an agent action to audit trail
        
        Args:
            id: Invoice record ID (optional for system-level actions)
            agent_name: Name of the agent
            action: Action performed
            reasoning: Agent's reasoning
            outcome: Outcome of the action
            human_override: Whether human overrode the decision
            metadata: Additional metadata
            
        Returns:
            Log entry result
        """
        try:
            import json
            
            with get_db_context() as db:
                query = text("""
                    INSERT INTO audit_log
                    (invoice_id, agent_name, action, reasoning, outcome, human_override, metadata)
                    VALUES
                    (:invoice_id, :agent_name, :action, :reasoning, :outcome, :human_override, :metadata)
                    RETURNING log_id, timestamp
                """)
                
                result = db.execute(query, {
                    "invoice_id": id,
                    "agent_name": agent_name,
                    "action": action,
                    "reasoning": reasoning,
                    "outcome": outcome,
                    "human_override": human_override,
                    "metadata": json.dumps(metadata) if metadata else None
                })
                
                log_id, timestamp = result.fetchone()
                db.commit()
                
                logger.info(f"Audit log entry created: {log_id} - {agent_name} - {action}")
                
                return {
                    "success": True,
                    "log_id": log_id,
                    "timestamp": timestamp.isoformat(),
                    "message": "Action logged successfully"
                }
                
        except Exception as e:
            logger.error(f"Error logging action: {str(e)}")
            return {"error": str(e)}
    
    def get_invoice_audit_trail(self, invoice_id: int) -> Dict[str, Any]:
        """
        Get complete audit trail for an invoice
        
        Args:
            invoice_id: Invoice ID
            
        Returns:
            Audit trail entries
        """
        try:
            with get_db_context() as db:
                query = text("""
                    SELECT log_id, agent_name, action, reasoning, timestamp, 
                           outcome, human_override, metadata
                    FROM audit_log
                    WHERE invoice_id = :invoice_id
                    ORDER BY timestamp
                """)
                
                results = db.execute(query, {"invoice_id": invoice_id}).fetchall()
                
                trail = []
                for row in results:
                    trail.append({
                        "log_id": row[0],
                        "agent_name": row[1],
                        "action": row[2],
                        "reasoning": row[3],
                        "timestamp": row[4].isoformat(),
                        "outcome": row[5],
                        "human_override": row[6],
                        "metadata": row[7]
                    })
                
                return {
                    "invoice_id": invoice_id,
                    "audit_trail": trail,
                    "count": len(trail)
                }
                
        except Exception as e:
            logger.error(f"Error getting audit trail: {str(e)}")
            return {"error": str(e)}
    
    def get_agent_activity(
        self,
        agent_name: str,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get activity log for a specific agent
        
        Args:
            agent_name: Name of the agent
            start_date: Start date filter
            end_date: End date filter
            
        Returns:
            Agent activity log
        """
        try:
            with get_db_context() as db:
                query_str = """
                    SELECT log_id, invoice_id, action, reasoning, timestamp, outcome
                    FROM audit_log
                    WHERE agent_name = :agent_name
                """
                
                params = {"agent_name": agent_name}
                
                if start_date:
                    query_str += " AND timestamp >= :start_date"
                    params["start_date"] = start_date
                
                if end_date:
                    query_str += " AND timestamp <= :end_date"
                    params["end_date"] = end_date
                
                query_str += " ORDER BY timestamp DESC"
                
                query = text(query_str)
                results = db.execute(query, params).fetchall()
                
                activities = []
                for row in results:
                    activities.append({
                        "log_id": row[0],
                        "invoice_id": row[1],
                        "action": row[2],
                        "reasoning": row[3],
                        "timestamp": row[4].isoformat(),
                        "outcome": row[5]
                    })
                
                return {
                    "agent_name": agent_name,
                    "activities": activities,
                    "count": len(activities)
                }
                
        except Exception as e:
            logger.error(f"Error getting agent activity: {str(e)}")
            return {"error": str(e)}
    
    def get_system_statistics(
        self,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Get system-wide statistics
        
        Args:
            start_date: Start date filter
            end_date: End date filter
            
        Returns:
            System statistics
        """
        try:
            with get_db_context() as db:
                # Build date filter
                date_filter = ""
                params = {}
                
                if start_date:
                    date_filter += " AND timestamp >= :start_date"
                    params["start_date"] = start_date
                
                if end_date:
                    date_filter += " AND timestamp <= :end_date"
                    params["end_date"] = end_date
                
                # Total actions
                total_query = text(f"""
                    SELECT COUNT(*) FROM audit_log WHERE 1=1 {date_filter}
                """)
                total_actions = db.execute(total_query, params).scalar()
                
                # Actions by agent
                agent_query = text(f"""
                    SELECT agent_name, COUNT(*) as action_count
                    FROM audit_log
                    WHERE 1=1 {date_filter}
                    GROUP BY agent_name
                    ORDER BY action_count DESC
                """)
                agent_results = db.execute(agent_query, params).fetchall()
                
                agents = [{"agent": row[0], "actions": row[1]} for row in agent_results]
                
                # Actions by outcome
                outcome_query = text(f"""
                    SELECT outcome, COUNT(*) as outcome_count
                    FROM audit_log
                    WHERE 1=1 {date_filter}
                    GROUP BY outcome
                """)
                outcome_results = db.execute(outcome_query, params).fetchall()
                
                outcomes = [{"outcome": row[0], "count": row[1]} for row in outcome_results]
                
                # Human overrides
                override_query = text(f"""
                    SELECT COUNT(*) FROM audit_log 
                    WHERE human_override = true {date_filter}
                """)
                human_overrides = db.execute(override_query, params).scalar()
                
                return {
                    "total_actions": total_actions,
                    "agents": agents,
                    "outcomes": outcomes,
                    "human_overrides": human_overrides,
                    "period": {
                        "start": start_date.isoformat() if start_date else None,
                        "end": end_date.isoformat() if end_date else None
                    }
                }
                
        except Exception as e:
            logger.error(f"Error getting system statistics: {str(e)}")
            return {"error": str(e)}
    
    def search_audit_logs(
        self,
        action: Optional[str] = None,
        outcome: Optional[str] = None,
        agent_name: Optional[str] = None,
        limit: int = 100
    ) -> Dict[str, Any]:
        """
        Search audit logs with filters
        
        Args:
            action: Filter by action
            outcome: Filter by outcome
            agent_name: Filter by agent name
            limit: Maximum results to return
            
        Returns:
            Matching audit log entries
        """
        try:
            with get_db_context() as db:
                query_str = """
                    SELECT log_id, invoice_id, agent_name, action, reasoning, 
                           timestamp, outcome, human_override
                    FROM audit_log
                    WHERE 1=1
                """
                
                params = {}
                
                if action:
                    query_str += " AND action = :action"
                    params["action"] = action
                
                if outcome:
                    query_str += " AND outcome = :outcome"
                    params["outcome"] = outcome
                
                if agent_name:
                    query_str += " AND agent_name = :agent_name"
                    params["agent_name"] = agent_name
                
                query_str += " ORDER BY timestamp DESC LIMIT :limit"
                params["limit"] = limit
                
                query = text(query_str)
                results = db.execute(query, params).fetchall()
                
                logs = []
                for row in results:
                    logs.append({
                        "log_id": row[0],
                        "invoice_id": row[1],
                        "agent_name": row[2],
                        "action": row[3],
                        "reasoning": row[4],
                        "timestamp": row[5].isoformat(),
                        "outcome": row[6],
                        "human_override": row[7]
                    })
                
                return {
                    "logs": logs,
                    "count": len(logs),
                    "filters": {
                        "action": action,
                        "outcome": outcome,
                        "agent_name": agent_name
                    }
                }
                
        except Exception as e:
            logger.error(f"Error searching audit logs: {str(e)}")
            return {"error": str(e)}


# Singleton instance
audit_mcp = AuditMCPServer()

# Made with Bob
