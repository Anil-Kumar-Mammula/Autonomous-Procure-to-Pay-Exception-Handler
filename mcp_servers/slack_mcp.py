"""
Slack MCP Server - Posts escalation alerts to AP manager channel
"""
import os
from typing import Dict, Any, Optional
from datetime import datetime
from slack_sdk import WebClient
from slack_sdk.errors import SlackApiError
from loguru import logger


class SlackMCPServer:
    """
    Slack MCP Server for escalation notifications
    """
    
    def __init__(self):
        self.name = "slack_mcp"
        self.bot_token = os.getenv("SLACK_BOT_TOKEN", "")
        self.channel_id = os.getenv("SLACK_CHANNEL_ID", "")
        
        if self.bot_token:
            self.client = WebClient(token=self.bot_token)
        else:
            self.client = None
            logger.warning("Slack bot token not configured")
        
        logger.info("Slack MCP Server initialized")
    
    def post_escalation_alert(
        self,
        invoice_id: int,
        invoice_number: str,
        vendor_name: str,
        exception_type: str,
        severity: str,
        amount: float,
        agent_reasoning: str,
        draft_decision: str,
        exception_details: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Post escalation alert to Slack channel
        
        Args:
            invoice_id: Invoice ID
            invoice_number: Invoice number
            vendor_name: Vendor name
            exception_type: Type of exception
            severity: Exception severity
            amount: Invoice amount
            agent_reasoning: Agent's reasoning
            draft_decision: Agent's draft decision
            exception_details: Additional exception details
            
        Returns:
            Result of posting operation
        """
        try:
            if not self.client:
                logger.warning("Slack client not configured, logging alert instead")
                return self._log_alert_fallback(
                    invoice_id, invoice_number, vendor_name, exception_type,
                    severity, amount, agent_reasoning, draft_decision
                )
            
            # Build Slack message blocks
            blocks = [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"🚨 Invoice Exception Escalation - {severity.upper()}",
                        "emoji": True
                    }
                },
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f"*Invoice Number:*\n{invoice_number}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Vendor:*\n{vendor_name}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Amount:*\n₹{amount:,.2f}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Exception Type:*\n{exception_type.replace('_', ' ').title()}"
                        }
                    ]
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*Agent Reasoning:*\n{agent_reasoning}"
                    }
                },
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": f"*Draft Decision:*\n{draft_decision}"
                    }
                }
            ]
            
            # Add exception details
            if exception_details:
                details_text = "*Exception Details:*\n"
                for key, value in exception_details.items():
                    details_text += f"• {key.replace('_', ' ').title()}: {value}\n"
                
                blocks.append({
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": details_text
                    }
                })
            
            # Add action buttons
            blocks.append({
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": "✅ Approve",
                            "emoji": True
                        },
                        "style": "primary",
                        "value": f"approve_{invoice_id}",
                        "action_id": f"approve_invoice_{invoice_id}"
                    },
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": "❌ Reject",
                            "emoji": True
                        },
                        "style": "danger",
                        "value": f"reject_{invoice_id}",
                        "action_id": f"reject_invoice_{invoice_id}"
                    },
                    {
                        "type": "button",
                        "text": {
                            "type": "plain_text",
                            "text": "🔍 Review Details",
                            "emoji": True
                        },
                        "value": f"review_{invoice_id}",
                        "action_id": f"review_invoice_{invoice_id}"
                    }
                ]
            })
            
            # Send message to Slack
            response = self.client.chat_postMessage(
                channel=self.channel_id,
                blocks=blocks,
                text=f"Invoice Exception: {invoice_number} - {exception_type}"
            )
            
            logger.info(f"Escalation alert posted to Slack for invoice {invoice_id}")
            return {
                "success": True,
                "message_ts": response["ts"],
                "channel": response["channel"],
                "message": "Alert posted successfully"
            }
            
        except SlackApiError as e:
            logger.error(f"Slack API error: {e.response['error']}")
            return {"error": f"Slack API error: {e.response['error']}"}
        except Exception as e:
            logger.error(f"Error posting to Slack: {str(e)}")
            return {"error": str(e)}
    
    def _log_alert_fallback(
        self,
        invoice_id: int,
        invoice_number: str,
        vendor_name: str,
        exception_type: str,
        severity: str,
        amount: float,
        agent_reasoning: str,
        draft_decision: str
    ) -> Dict[str, Any]:
        """
        Fallback method to log alert when Slack is not configured
        """
        alert_message = f"""
        ========================================
        ESCALATION ALERT - {severity.upper()}
        ========================================
        Invoice Number: {invoice_number}
        Vendor: {vendor_name}
        Amount: ₹{amount:,.2f}
        Exception Type: {exception_type}
        
        Agent Reasoning:
        {agent_reasoning}
        
        Draft Decision:
        {draft_decision}
        ========================================
        """
        
        logger.warning(alert_message)
        
        return {
            "success": True,
            "message": "Alert logged (Slack not configured)",
            "fallback": True
        }
    
    def post_resolution_update(
        self,
        invoice_id: int,
        invoice_number: str,
        resolution: str,
        resolved_by: str,
        message_ts: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Post resolution update to Slack thread
        
        Args:
            invoice_id: Invoice ID
            invoice_number: Invoice number
            resolution: Resolution description
            resolved_by: Who resolved it
            message_ts: Original message timestamp (for threading)
            
        Returns:
            Result of posting operation
        """
        try:
            if not self.client:
                logger.info(f"Resolution update for invoice {invoice_id}: {resolution}")
                return {"success": True, "fallback": True}
            
            text = f"✅ *Resolution Update*\n\n*Invoice:* {invoice_number}\n*Resolved By:* {resolved_by}\n*Resolution:* {resolution}"
            
            if message_ts:
                # Reply in thread
                response = self.client.chat_postMessage(
                    channel=self.channel_id,
                    thread_ts=message_ts,
                    text=text
                )
            else:
                # Post new message
                response = self.client.chat_postMessage(
                    channel=self.channel_id,
                    text=text
                )
            
            logger.info(f"Resolution update posted to Slack for invoice {invoice_id}")
            return {
                "success": True,
                "message_ts": response["ts"],
                "message": "Resolution update posted"
            }
            
        except SlackApiError as e:
            logger.error(f"Slack API error: {e.response['error']}")
            return {"error": f"Slack API error: {e.response['error']}"}
        except Exception as e:
            logger.error(f"Error posting resolution update: {str(e)}")
            return {"error": str(e)}
    
    def post_summary_report(
        self,
        period: str,
        total_invoices: int,
        auto_approved: int,
        exceptions: int,
        escalated: int,
        avg_processing_time: float
    ) -> Dict[str, Any]:
        """
        Post summary report to Slack
        
        Args:
            period: Reporting period
            total_invoices: Total invoices processed
            auto_approved: Number auto-approved
            exceptions: Number of exceptions
            escalated: Number escalated
            avg_processing_time: Average processing time in seconds
            
        Returns:
            Result of posting operation
        """
        try:
            if not self.client:
                logger.info(f"Summary report for {period}: {total_invoices} invoices processed")
                return {"success": True, "fallback": True}
            
            auto_approve_pct = (auto_approved / total_invoices * 100) if total_invoices > 0 else 0
            
            blocks = [
                {
                    "type": "header",
                    "text": {
                        "type": "plain_text",
                        "text": f"📊 P2P Agent Summary Report - {period}",
                        "emoji": True
                    }
                },
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f"*Total Invoices:*\n{total_invoices}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Auto-Approved:*\n{auto_approved} ({auto_approve_pct:.1f}%)"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Exceptions:*\n{exceptions}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Escalated:*\n{escalated}"
                        },
                        {
                            "type": "mrkdwn",
                            "text": f"*Avg Processing Time:*\n{avg_processing_time:.1f}s"
                        }
                    ]
                }
            ]
            
            response = self.client.chat_postMessage(
                channel=self.channel_id,
                blocks=blocks,
                text=f"P2P Agent Summary Report - {period}"
            )
            
            logger.info(f"Summary report posted to Slack for {period}")
            return {
                "success": True,
                "message_ts": response["ts"],
                "message": "Summary report posted"
            }
            
        except SlackApiError as e:
            logger.error(f"Slack API error: {e.response['error']}")
            return {"error": f"Slack API error: {e.response['error']}"}
        except Exception as e:
            logger.error(f"Error posting summary report: {str(e)}")
            return {"error": str(e)}


# Singleton instance
slack_mcp = SlackMCPServer()

# Made with Bob
