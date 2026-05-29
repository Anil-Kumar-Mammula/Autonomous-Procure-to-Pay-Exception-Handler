"""
Email MCP Server - Sends and receives structured supplier emails
Uses Gmail API or SMTP for sending emails
"""
import os
import json
from typing import Dict, Any, Optional
from datetime import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from sqlalchemy import text
from db.database import get_db_context
from loguru import logger


class EmailMCPServer:
    """
    Email MCP Server for supplier communications
    """
    
    def __init__(self):
        self.name = "email_mcp"
        self.smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.gmail_user = os.getenv("GMAIL_USER", "")
        self.gmail_password = os.getenv("GMAIL_APP_PASSWORD", "")
        logger.info("Email MCP Server initialized")
    
    def draft_supplier_email(
        self,
        invoice_id: int,
        vendor_email: str,
        exception_type: str,
        exception_details: Dict[str, Any],
        exception_reason: str = None,
        action_required: str = None
    ) -> Dict[str, Any]:
        """
        Draft a structured email to supplier about invoice exception
        
        Args:
            invoice_id: Invoice ID
            vendor_email: Vendor email address
            exception_type: Type of exception
            exception_details: Details about the exception
            exception_reason: Detailed reason for exception
            action_required: Required actions to resolve
            
        Returns:
            Drafted email content
        """
        try:
            # Generate subject based on exception type
            subject_map = {
                "price_variance": "Invoice Price Variance Query",
                "quantity_mismatch": "Invoice Quantity Mismatch",
                "missing_po": "Missing Purchase Order Reference",
                "blocked_vendor": "Invoice from Blocked Vendor",
                "duplicate_invoice": "Duplicate Invoice Detected",
                "vendor_not_found": "Vendor Verification Required",
                "missing_grn": "Missing Goods Receipt",
                "tolerance_exceeded": "Invoice Tolerance Exceeded"
            }
            
            subject = f"Invoice Exception - {subject_map.get(exception_type, 'Query Required')}"
            
            # Generate email body
            body = f"""Dear Supplier,

We have received your invoice (Invoice ID: {invoice_id}) and our automated system has detected the following exception:

Exception Type: {exception_type.replace('_', ' ').title()}
"""
            
            # Add detailed reason if available
            if exception_reason:
                body += f"\nReason:\n{exception_reason}\n"
            
            # Add exception details
            if exception_details:
                body += "\nDetails:\n"
                for key, value in exception_details.items():
                    body += f"- {key.replace('_', ' ').title()}: {value}\n"
            
            # Add action required if available
            if action_required:
                body += f"\nRequired Actions:\n{action_required}\n"
            
            body += """

Could you please review the information above and provide clarification or corrected documentation?

This is an automated message from our Procure-to-Pay system. Please reply to this email with the necessary information.

Best regards,
Accounts Payable Team
Automated P2P System
"""
            
            draft = {
                "subject": subject,
                "body": body,
                "to": vendor_email,
                "invoice_id": invoice_id,
                "exception_type": exception_type
            }
            
            logger.info(f"Email drafted for invoice {invoice_id} with detailed exception info")
            return draft
            
        except Exception as e:
            logger.error(f"Error drafting email: {str(e)}")
            return {"error": str(e)}
    
    def draft_approval_email(
        self,
        invoice_data: Dict[str, Any],
        vendor_email: str,
        vendor_name: str
    ) -> Dict[str, Any]:
        """
        Draft approval notification email to vendor
        
        Args:
            invoice_data: Invoice data
            vendor_email: Vendor email
            vendor_name: Vendor name
            
        Returns:
            Drafted email
        """
        try:
            invoice_number = invoice_data.get("invoice_number", "N/A")
            total = invoice_data.get("total", 0)
            
            subject = f"Invoice Approved - {invoice_number}"
            
            body = f"""Dear {vendor_name},

We are pleased to inform you that your invoice has been approved for payment.

Invoice Details:
- Invoice Number: {invoice_number}
- Invoice Amount: ₹{total:,.2f}
- Status: APPROVED
- Approval Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Your invoice has passed all validation checks and has been posted to our ERP system for payment processing.

Payment will be processed according to the agreed payment terms.

Thank you for your business.

Best regards,
Accounts Payable Team
Automated P2P System
"""
            
            return {
                "subject": subject,
                "body": body,
                "to": vendor_email
            }
            
        except Exception as e:
            logger.error(f"Error drafting approval email: {str(e)}")
            return {"error": str(e)}
    
    def draft_rejection_email(
        self,
        invoice_data: Dict[str, Any],
        vendor_email: str,
        vendor_name: str,
        rejection_reason: str
    ) -> Dict[str, Any]:
        """
        Draft rejection notification email to vendor
        
        Args:
            invoice_data: Invoice data
            vendor_email: Vendor email
            vendor_name: Vendor name
            rejection_reason: Reason for rejection
            
        Returns:
            Drafted email
        """
        try:
            invoice_number = invoice_data.get("invoice_number", "N/A")
            
            subject = f"Invoice Rejected - {invoice_number}"
            
            body = f"""Dear {vendor_name},

We regret to inform you that your invoice has been rejected.

Invoice Details:
- Invoice Number: {invoice_number}
- Status: REJECTED
- Rejection Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Reason for Rejection:
{rejection_reason}

Action Required:
Please review the rejection reason and submit a corrected invoice if applicable.

If you believe this rejection is in error, please contact our Accounts Payable team.

Best regards,
Accounts Payable Team
Automated P2P System
"""
            
            return {
                "subject": subject,
                "body": body,
                "to": vendor_email
            }
            
        except Exception as e:
            logger.error(f"Error drafting rejection email: {str(e)}")
            return {"error": str(e)}
    
    def draft_status_update_email(
        self,
        invoice_data: Dict[str, Any],
        vendor_email: str,
        vendor_name: str,
        status: str,
        message: str
    ) -> Dict[str, Any]:
        """
        Draft status update email to vendor
        
        Args:
            invoice_data: Invoice data
            vendor_email: Vendor email
            vendor_name: Vendor name
            status: Current status
            message: Status message
            
        Returns:
            Drafted email
        """
        try:
            invoice_number = invoice_data.get("invoice_number", "N/A")
            total = invoice_data.get("total", 0)
            
            # Capitalize status for display
            status_display = status.replace('_', ' ').title()
            
            subject = f"Invoice Status Update - {invoice_number}"
            
            body = f"""Dear {vendor_name},

This is an automated status update for your invoice.

Invoice Details:
- Invoice Number: {invoice_number}
- Amount: ₹{total:,.2f}
- Status: {status_display.upper()}

{message}

If you have any questions, please contact our Accounts Payable team.

Best regards,
Accounts Payable Team
Automated P2P System
"""
            
            return {
                "subject": subject,
                "body": body,
                "to": vendor_email
            }
            
        except Exception as e:
            logger.error(f"Error drafting status update email: {str(e)}")
            return {"error": str(e)}
    
    def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        invoice_id: int,
        vendor_id: int
    ) -> Dict[str, Any]:
        """
        Send email to supplier
        
        Args:
            to_email: Recipient email
            subject: Email subject
            body: Email body
            invoice_id: Invoice ID
            vendor_id: Vendor ID
            
        Returns:
            Send result
        """
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.gmail_user
            msg['To'] = to_email
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Send email via SMTP
            with smtplib.SMTP(self.smtp_host, self.smtp_port) as server:
                server.starttls()
                server.login(self.gmail_user, self.gmail_password)
                server.send_message(msg)
            
            # Log communication in database
            thread_id = f"thread-inv-{invoice_id}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            
            with get_db_context() as db:
                query = text("""
                    INSERT INTO supplier_comms
                    (invoice_id, vendor_id, direction, subject, body, sent_at, status, thread_id)
                    VALUES
                    (:invoice_id, :vendor_id, 'sent', :subject, :body, :sent_at, 'sent', :thread_id)
                    RETURNING comm_id
                """)
                
                result = db.execute(query, {
                    "invoice_id": invoice_id,
                    "vendor_id": vendor_id,
                    "subject": subject,
                    "body": body,
                    "sent_at": datetime.now(),
                    "thread_id": thread_id
                })
                
                comm_id = result.fetchone()[0]
                db.commit()
            
            logger.info(f"Email sent to {to_email} for invoice {invoice_id}")
            return {
                "success": True,
                "comm_id": comm_id,
                "thread_id": thread_id,
                "message": "Email sent successfully"
            }
            
        except Exception as e:
            logger.error(f"Error sending email: {str(e)}")
            
            # Log failed attempt
            try:
                with get_db_context() as db:
                    query = text("""
                        INSERT INTO supplier_comms 
                        (invoice_id, vendor_id, direction, subject, body, sent_at, status, thread_id)
                        VALUES 
                        (:invoice_id, :vendor_id, 'sent', :subject, :body, :sent_at, 'failed', :thread_id)
                    """)
                    
                    db.execute(query, {
                        "invoice_id": invoice_id,
                        "vendor_id": vendor_id,
                        "subject": subject,
                        "body": body,
                        "sent_at": datetime.now(),
                        "thread_id": f"failed-{datetime.now().strftime('%Y%m%d%H%M%S')}"
                    })
                    db.commit()
            except:
                pass
            
            return {"error": str(e)}
    
    def receive_email_reply(
        self,
        thread_id: str,
        reply_body: str,
        received_at: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Process received email reply from supplier
        
        Args:
            thread_id: Email thread ID
            reply_body: Reply email body
            received_at: When reply was received
            
        Returns:
            Processing result
        """
        try:
            if received_at is None:
                received_at = datetime.now()
            
            with get_db_context() as db:
                # Find original communication
                query = text("""
                    SELECT invoice_id, vendor_id, subject
                    FROM supplier_comms
                    WHERE thread_id = :thread_id AND direction = 'sent'
                    ORDER BY sent_at DESC
                    LIMIT 1
                """)
                
                result = db.execute(query, {"thread_id": thread_id}).fetchone()
                
                if not result:
                    return {"error": "Original email thread not found"}
                
                invoice_id, vendor_id, original_subject = result
                
                # Insert reply
                insert_query = text("""
                    INSERT INTO supplier_comms 
                    (invoice_id, vendor_id, direction, subject, body, replied_at, status, thread_id)
                    VALUES 
                    (:invoice_id, :vendor_id, 'received', :subject, :body, :replied_at, 'replied', :thread_id)
                    RETURNING comm_id
                """)
                
                reply_result = db.execute(insert_query, {
                    "invoice_id": invoice_id,
                    "vendor_id": vendor_id,
                    "subject": f"Re: {original_subject}",
                    "body": reply_body,
                    "replied_at": received_at,
                    "thread_id": thread_id
                })
                
                comm_id = reply_result.fetchone()[0]
                
                # Update original communication with reply timestamp
                update_query = text("""
                    UPDATE supplier_comms 
                    SET replied_at = :replied_at, status = 'replied'
                    WHERE thread_id = :thread_id AND direction = 'sent'
                """)
                
                db.execute(update_query, {
                    "replied_at": received_at,
                    "thread_id": thread_id
                })
                
                db.commit()
            
            logger.info(f"Email reply received for thread {thread_id}")
            return {
                "success": True,
                "comm_id": comm_id,
                "invoice_id": invoice_id,
                "vendor_id": vendor_id,
                "message": "Reply processed successfully"
            }
            
        except Exception as e:
            logger.error(f"Error processing email reply: {str(e)}")
            return {"error": str(e)}
    
    def get_communication_history(self, invoice_id: int) -> Dict[str, Any]:
        """
        Get all communications for an invoice
        
        Args:
            invoice_id: Invoice ID
            
        Returns:
            Communication history
        """
        try:
            with get_db_context() as db:
                query = text("""
                    SELECT comm_id, direction, subject, body, sent_at, replied_at, status, thread_id
                    FROM supplier_comms
                    WHERE invoice_id = :invoice_id
                    ORDER BY COALESCE(sent_at, replied_at, created_at)
                """)
                
                results = db.execute(query, {"invoice_id": invoice_id}).fetchall()
                
                history = []
                for row in results:
                    history.append({
                        "comm_id": row[0],
                        "direction": row[1],
                        "subject": row[2],
                        "body": row[3],
                        "sent_at": row[4].isoformat() if row[4] else None,
                        "replied_at": row[5].isoformat() if row[5] else None,
                        "status": row[6],
                        "thread_id": row[7]
                    })
                
                return {
                    "invoice_id": invoice_id,
                    "communications": history,
                    "count": len(history)
                }
                
        except Exception as e:
            logger.error(f"Error getting communication history: {str(e)}")
            return {"error": str(e)}


# Singleton instance
email_mcp = EmailMCPServer()

# Made with Bob
