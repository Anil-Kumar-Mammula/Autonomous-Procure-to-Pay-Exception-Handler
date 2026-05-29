"""
FastAPI Main Application - Entry point for P2P Agent System
"""
import os
import shutil
from datetime import datetime
from typing import Optional
from fastapi import FastAPI, File, UploadFile, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from loguru import logger

from orchestrator import orchestrator
from mcp_servers.audit_mcp import audit_mcp
from db.database import init_db, close_db

# Configure logger
logger.add(
    "logs/p2p_agent.log",
    rotation="500 MB",
    retention="10 days",
    level="INFO"
)

# Create FastAPI app
app = FastAPI(
    title="P2P Exception Handler",
    description="Autonomous Procure-to-Pay Exception Handler with Multi-Agent Orchestration",
    version="1.0.0"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Ensure upload directory exists
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./InvoiceDeposit")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Mount static files for serving uploads and frontend
app.mount("/InvoiceDeposit", StaticFiles(directory="InvoiceDeposit"), name="InvoiceDeposit")
app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")


# Pydantic models
class InvoiceUploadResponse(BaseModel):
    success: bool
    message: str
    invoice_id: Optional[int] = None
    file_path: Optional[str] = None
    processing_started: bool = False


class ProcessingStatusResponse(BaseModel):
    success: bool
    invoice_id: int
    status: str
    final_decision: Optional[str] = None
    details: Optional[dict] = None


class SupplierResponseRequest(BaseModel):
    thread_id: str
    response_body: str


class WebhookResponse(BaseModel):
    success: bool
    message: str


# Startup and shutdown events
@app.on_event("startup")
async def startup_event():
    """Initialize database and services on startup"""
    logger.info("Starting P2P Agent System...")
    try:
        init_db()
        logger.info("Database initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize database: {str(e)}")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down P2P Agent System...")
    try:
        close_db()
        logger.info("Database connections closed")
    except Exception as e:
        logger.error(f"Error during shutdown: {str(e)}")


# Health check endpoint
@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "service": "P2P Exception Handler"
    }


# Invoice upload endpoint
@app.post("/api/invoices/upload", response_model=InvoiceUploadResponse)
async def upload_invoice(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    """
    Upload invoice PDF and trigger processing
    
    Args:
        file: Invoice PDF file
        
    Returns:
        Upload response with processing status
    """
    try:
        logger.info(f"Received invoice upload: {file.filename}")
        
        # Validate file type
        if not file.filename.endswith('.pdf'):
            raise HTTPException(
                status_code=400,
                detail="Only PDF files are supported"
            )
        
        # Generate unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"invoice_{timestamp}_{file.filename}"
        file_path = os.path.join(UPLOAD_DIR, filename)
        
        # Save file
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        logger.info(f"Invoice saved to: {file_path}")
        
        # Create initial invoice record in database to satisfy foreign key constraints
        from sqlalchemy import text
        from db.database import get_db_context
        
        with get_db_context() as db:
            query = text("""
                INSERT INTO invoices
                (invoice_id, vendor_id, file_path, status, created_at)
                VALUES
                (:invoice_id, :vendor_id, :file_path, :status, :created_at)
                RETURNING id
            """)
            
            result = db.execute(query, {
                "invoice_id": f"PENDING-{timestamp}",  # Temporary invoice number
                "vendor_id": None,  # Will be updated by parser agent
                "file_path": file_path,
                "status": "processing",
                "created_at": datetime.now()
            })
            
            invoice_record_id = result.fetchone()[0]
            db.commit()
        
        logger.info(f"Invoice record created with ID: {invoice_record_id}")
        
        # Trigger background processing with the database record ID
        background_tasks.add_task(
            process_invoice_background,
            file_path=file_path,
            invoice_id=invoice_record_id
        )
        
        return InvoiceUploadResponse(
            success=True,
            message="Invoice uploaded successfully and processing started",
            invoice_id=invoice_record_id,
            file_path=file_path,
            processing_started=True
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading invoice: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to upload invoice: {str(e)}"
        )


def process_invoice_background(file_path: str, invoice_id: int):
    """
    Background task to process invoice
    
    Args:
        file_path: Path to invoice file
        invoice_id: Invoice ID
    """
    try:
        logger.info(f"Starting background processing for invoice {invoice_id}")
        
        # Process invoice through orchestrator
        result = orchestrator.process_invoice(
            invoice_file_path=file_path,
            invoice_id=invoice_id
        )
        
        if result["success"]:
            logger.info(f"Invoice {invoice_id} processed successfully: {result['final_decision']}")
        else:
            logger.error(f"Invoice {invoice_id} processing failed: {result.get('error')}")
        
    except Exception as e:
        logger.error(f"Error in background processing: {str(e)}")


# Get all invoices
@app.get("/api/invoices/all")
async def get_all_invoices():
    """
    Get all invoices with their current status
    
    Returns:
        List of all invoices
    """
    try:
        from sqlalchemy import text
        from db.database import get_db_context
        
        with get_db_context() as db:
            query = text("""
                SELECT
                    i.id,
                    i.invoice_id,
                    i.vendor_id,
                    v.name as vendor_name,
                    i.total,
                    i.status,
                    COALESCE(eq.exception_type, i.exception_type) as exception_type,
                    i.file_path,
                    i.created_at,
                    i.updated_at,
                    i.agent_decision,
                    i.exception_reason,
                    i.action_required,
                    i.resolution
                FROM invoices i
                LEFT JOIN vendors v ON i.vendor_id = v.vendor_id
                LEFT JOIN exception_queue eq ON i.id = eq.invoice_id
                ORDER BY i.created_at DESC
                LIMIT 100
            """)
            
            results = db.execute(query).fetchall()
            
            invoices = []
            for row in results:
                invoices.append({
                    "id": row[0],
                    "invoice_number": row[1] or "PENDING",
                    "vendor_id": row[2],
                    "vendor_name": row[3] or "Unknown",
                    "total": float(row[4]) if row[4] else 0.0,
                    "status": row[5],
                    "exception_type": row[6],
                    "file_path": row[7],
                    "created_at": row[8].isoformat() if row[8] else None,
                    "updated_at": row[9].isoformat() if row[9] else None,
                    "agent_decision": row[10],
                    "exception_reason": row[11],
                    "action_required": row[12],
                    "resolution": row[13]
                })
            
            return {
                "success": True,
                "invoices": invoices,
                "total_count": len(invoices)
            }
            
    except Exception as e:
        logger.error(f"Error fetching invoices: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to fetch invoices: {str(e)}"
        )

# Delete invoice
@app.delete("/api/invoices/{invoice_id}")
async def delete_invoice(invoice_id: int):
    """
    Delete an invoice and all related records
    
    Args:
        invoice_id: Invoice ID to delete
        
    Returns:
        Deletion result
    """
    try:
        from sqlalchemy import text
        from db.database import get_db_context
        
        with get_db_context() as db:
            # Check if invoice exists
            check_query = text("SELECT id, file_path FROM invoices WHERE id = :id")
            result = db.execute(check_query, {"id": invoice_id}).fetchone()
            
            if not result:
                raise HTTPException(
                    status_code=404,
                    detail=f"Invoice {invoice_id} not found"
                )
            
            file_path = result[1]
            
            # Delete from audit_log first (foreign key constraint)
            delete_audit = text("DELETE FROM audit_log WHERE invoice_id = :id")
            db.execute(delete_audit, {"id": invoice_id})
            
            # Delete from exception_queue
            delete_queue = text("DELETE FROM exception_queue WHERE invoice_id = :id")
            db.execute(delete_queue, {"id": invoice_id})
            
            # Delete from supplier_comms
            delete_comms = text("DELETE FROM supplier_comms WHERE invoice_id = :id")
            db.execute(delete_comms, {"id": invoice_id})
            
            # Delete the invoice
            delete_invoice = text("DELETE FROM invoices WHERE id = :id")
            db.execute(delete_invoice, {"id": invoice_id})
            
            db.commit()
            
            # Delete the physical file if it exists
            if file_path and os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info(f"Deleted file: {file_path}")
                except Exception as e:
                    logger.warning(f"Could not delete file {file_path}: {str(e)}")
            
            logger.info(f"Invoice {invoice_id} deleted successfully")
            return {
                "success": True,
                "message": f"Invoice {invoice_id} deleted successfully"
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error deleting invoice: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to delete invoice: {str(e)}"
        )

# Override approve invoice (Admin only)
@app.post("/api/invoices/{invoice_id}/override-approve")
async def override_approve_invoice(invoice_id: int):
    """
    Admin override to approve an on-hold invoice
    
    Args:
        invoice_id: Invoice ID to approve
        
    Returns:
        Approval result with email confirmation
    """
    try:
        from sqlalchemy import text
        from db.database import get_db_context
        from mcp_servers.email_mcp import email_mcp
        from mcp_servers.erp_mcp import erp_mcp
        
        with get_db_context() as db:
            # Get invoice details
            query = text("""
                SELECT 
                    i.id,
                    i.invoice_id as invoice_number,
                    i.vendor_id,
                    v.name as vendor_name,
                    v.email as vendor_email,
                    i.total,
                    i.status
                FROM invoices i
                LEFT JOIN vendors v ON i.vendor_id = v.vendor_id
                WHERE i.id = :id
            """)
            
            result = db.execute(query, {"id": invoice_id}).fetchone()
            
            if not result:
                raise HTTPException(
                    status_code=404,
                    detail=f"Invoice {invoice_id} not found"
                )
            
            invoice_data = {
                "id": result[0],
                "invoice_number": result[1],
                "vendor_id": result[2],
                "vendor_name": result[3],
                "vendor_email": result[4],
                "total": float(result[5]) if result[5] else 0.0,
                "status": result[6]
            }
            
            # Check if invoice is on-hold
            if invoice_data["status"] != "on_hold":
                raise HTTPException(
                    status_code=400,
                    detail=f"Invoice is not on-hold (current status: {invoice_data['status']}). Only on-hold invoices can be overridden."
                )
            
            # Update invoice status to approved
            update_result = erp_mcp.update_invoice_status(
                id=invoice_id,
                status="approved",
                resolution="Admin override approval"
            )
            
            if "error" in update_result:
                raise HTTPException(
                    status_code=500,
                    detail=f"Failed to update invoice status: {update_result.get('error')}"
                )
            
            logger.info(f"Admin override: Invoice {invoice_id} approved")
            
            # Remove from exception queue
            delete_queue = text("DELETE FROM exception_queue WHERE invoice_id = :id")
            db.execute(delete_queue, {"id": invoice_id})
            db.commit()
            logger.info(f"Removed invoice {invoice_id} from exception queue")
            
            # Send approval email to vendor
            if invoice_data["vendor_email"]:
                email_message = f"""Your invoice has been approved and processed successfully.

The payment will be processed according to the agreed payment terms.

Thank you for your business!"""
                
                # Draft approval email
                email_draft = email_mcp.draft_status_update_email(
                    invoice_data={
                        "invoice_number": invoice_data["invoice_number"],
                        "total": invoice_data["total"]
                    },
                    vendor_email=invoice_data["vendor_email"],
                    vendor_name=invoice_data["vendor_name"],
                    status="approved",
                    message=email_message
                )
                
                # Update subject
                email_draft["subject"] = f"Invoice {invoice_data['invoice_number']} - APPROVED"
                
                # Send email
                email_result = email_mcp.send_email(
                    to_email=email_draft["to"],
                    subject=email_draft["subject"],
                    body=email_draft["body"],
                    invoice_id=invoice_id,
                    vendor_id=invoice_data["vendor_id"]
                )
                
                if "error" in email_result:
                    logger.warning(f"Failed to send approval email: {email_result['error']}")
                    email_sent = False
                else:
                    logger.info(f"Approval email sent to {invoice_data['vendor_email']}")
                    email_sent = True
            else:
                email_sent = False
                logger.warning(f"No vendor email found for invoice {invoice_id}")
            
            # Log audit trail
            audit_mcp.log_action(
                id=invoice_id,
                agent_name="admin",
                action="override_approval",
                reasoning="Admin manually approved on-hold invoice",
                outcome="approved",
                metadata={
                    "previous_status": "on_hold",
                    "new_status": "approved",
                    "email_sent": email_sent
                }
            )
            
            return {
                "success": True,
                "message": f"Invoice {invoice_data['invoice_number']} approved successfully",
                "invoice_id": invoice_id,
                "email_sent": email_sent
            }
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in override approval: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to override approve invoice: {str(e)}"
        )




# Get invoice processing status
@app.get("/api/invoices/{invoice_id}/status")
async def get_invoice_status(invoice_id: int):
    """
    Get processing status and details of an invoice
    
    Args:
        invoice_id: Invoice ID
        
    Returns:
        Invoice details and processing status
    """
    try:
        from sqlalchemy import text
        from db.database import get_db_context
        
        # Get invoice details from database
        with get_db_context() as db:
            query = text("""
                SELECT
                    id, invoice_number, vendor_name, invoice_date,
                    total, po_number, status, final_decision,
                    resolution, exception_reason, agent_decision,
                    file_path, created_at, updated_at
                FROM invoices
                WHERE id = :invoice_id
            """)
            result = db.execute(query, {"invoice_id": invoice_id}).fetchone()
            
            if not result:
                raise HTTPException(
                    status_code=404,
                    detail=f"Invoice {invoice_id} not found"
                )
            
            # Convert result to dictionary
            invoice_data = {
                "id": result[0],
                "invoice_number": result[1],
                "vendor_name": result[2],
                "invoice_date": result[3].isoformat() if result[3] else None,
                "total": float(result[4]) if result[4] else None,
                "po_number": result[5],
                "status": result[6],
                "final_decision": result[7],
                "resolution": result[8],
                "exception_reason": result[9],
                "agent_decision": result[10],
                "file_path": result[11],
                "created_at": result[12].isoformat() if result[12] else None,
                "updated_at": result[13].isoformat() if result[13] else None
            }
        
        return {
            "success": True,
            **invoice_data
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting invoice status: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get invoice status: {str(e)}"
        )


# Get invoice audit trail
@app.get("/api/invoices/{invoice_id}/audit")
async def get_invoice_audit(invoice_id: int):
    """
    Get complete audit trail for an invoice
    
    Args:
        invoice_id: Invoice ID
        
    Returns:
        Audit trail
    """
    try:
        audit_trail = audit_mcp.get_invoice_audit_trail(invoice_id)
        
        if "error" in audit_trail:
            raise HTTPException(
                status_code=404,
                detail=f"Invoice {invoice_id} not found"
            )
        
        return audit_trail
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error getting audit trail: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get audit trail: {str(e)}"
        )


# Webhook for supplier email replies
@app.post("/api/webhooks/supplier-reply/{invoice_id}", response_model=WebhookResponse)
async def supplier_reply_webhook(
    invoice_id: int,
    background_tasks: BackgroundTasks,
    reply: SupplierResponseRequest
):
    """
    Webhook endpoint for supplier email replies
    
    Args:
        invoice_id: Invoice ID
        reply: Supplier response data
        
    Returns:
        Webhook response
    """
    try:
        logger.info(f"Received supplier reply for invoice {invoice_id}")
        
        # Trigger background processing to resume workflow
        background_tasks.add_task(
            resume_workflow_background,
            invoice_id=invoice_id,
            thread_id=reply.thread_id,
            response_body=reply.response_body
        )
        
        return WebhookResponse(
            success=True,
            message="Supplier response received and processing resumed"
        )
        
    except Exception as e:
        logger.error(f"Error processing supplier reply: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to process supplier reply: {str(e)}"
        )


def resume_workflow_background(invoice_id: int, thread_id: str, response_body: str):
    """
    Background task to resume workflow after supplier response
    
    Args:
        invoice_id: Invoice ID
        thread_id: Email thread ID
        response_body: Supplier's response
    """
    try:
        logger.info(f"Resuming workflow for invoice {invoice_id}")
        
        result = orchestrator.resume_from_supplier_response(
            invoice_id=invoice_id,
            thread_id=thread_id,
            response_body=response_body
        )
        
        if result["success"]:
            logger.info(f"Workflow resumed successfully for invoice {invoice_id}")
        else:
            logger.error(f"Failed to resume workflow: {result.get('error')}")
        
    except Exception as e:
        logger.error(f"Error resuming workflow: {str(e)}")


# Get system statistics
@app.get("/api/statistics")
async def get_statistics():
    """
    Get system-wide statistics
    
    Returns:
        System statistics
    """
    try:
        from sqlalchemy import text
        from db.database import get_db_context
        
        with get_db_context() as db:
            # Total invoices
            total_query = text("SELECT COUNT(*) FROM invoices")
            total_invoices = db.execute(total_query).scalar() or 0
            
            # Pending review (on_hold status)
            pending_query = text("SELECT COUNT(*) FROM invoices WHERE status = 'on_hold'")
            pending_review = db.execute(pending_query).scalar() or 0
            
            # Exceptions (from exception_queue)
            exception_query = text("SELECT COUNT(*) FROM exception_queue")
            exceptions = db.execute(exception_query).scalar() or 0
            
            # Auto-approved (check for auto-approved in resolution field)
            auto_approved_query = text("""
                SELECT COUNT(*) FROM invoices
                WHERE status = 'approved'
                AND (resolution LIKE '%Auto-approved%' OR resolution LIKE '%auto-approved%')
            """)
            auto_approved = db.execute(auto_approved_query).scalar() or 0
            
            return {
                "total_invoices": total_invoices,
                "pending_review": pending_review,
                "exceptions": exceptions,
                "auto_approved": auto_approved
            }
        
    except Exception as e:
        logger.error(f"Error getting statistics: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get statistics: {str(e)}"
        )


# Get exception queue
@app.get("/api/exceptions/queue")
async def get_exception_queue():
    """
    Get current exception queue
    
    Returns:
        Exception queue entries
    """
    try:
        from sqlalchemy import text
        from db.database import get_db_context
        
        with get_db_context() as db:
            query = text("""
                SELECT eq.queue_id, eq.invoice_id, i.invoice_id, v.name as vendor_name,
                       eq.exception_type, eq.severity, eq.assigned_to, eq.status,
                       eq.sla_deadline, eq.created_at
                FROM exception_queue eq
                JOIN invoices i ON eq.invoice_id = i.id
                JOIN vendors v ON i.vendor_id = v.vendor_id
                WHERE eq.status IN ('open', 'in_progress')
                ORDER BY eq.severity DESC, eq.sla_deadline ASC
            """)
            
            results = db.execute(query).fetchall()
            
            queue = []
            for row in results:
                queue.append({
                    "queue_id": row[0],
                    "invoice_id": row[1],
                    "invoice_number": row[2],
                    "vendor_name": row[3],
                    "exception_type": row[4],
                    "severity": row[5],
                    "assigned_to": row[6],
                    "status": row[7],
                    "sla_deadline": row[8].isoformat() if row[8] else None,
                    "created_at": row[9].isoformat() if row[9] else None
                })
            
            return {
                "success": True,
                "queue": queue,
                "count": len(queue)
            }
        
    except Exception as e:
        logger.error(f"Error getting exception queue: {str(e)}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to get exception queue: {str(e)}"
        )


if __name__ == "__main__":
    import uvicorn
    
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    reload = os.getenv("API_RELOAD", "true").lower() == "true"
    
    logger.info(f"Starting FastAPI server on {host}:{port}")
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=reload
    )

# Made with Bob
