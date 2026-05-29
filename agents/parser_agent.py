"""
Document Parser Agent - Extracts invoice data from PDF documents
Uses OCR and Claude vision for extraction
"""
import os
import json
from typing import Dict, Any, Optional
from datetime import datetime
import PyPDF2
import pdfplumber
from groq import Groq
from loguru import logger
from mcp_servers.audit_mcp import audit_mcp


class DocumentParserAgent:
    """
    Agent responsible for parsing invoice documents
    """
    
    def __init__(self):
        self.name = "parser_agent"
        self.groq_key = os.getenv("GROQ_API_KEY", "")
        self.groq_model = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
        if self.groq_key:
            self.client = Groq(api_key=self.groq_key)
        else:
            self.client = None
            logger.warning("GROQ API key not configured")
        
        logger.info("Document Parser Agent initialized")
    
    def extract_invoice(self, file_path: str, invoice_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Main method to extract invoice data from PDF
        
        Args:
            file_path: Path to invoice PDF file
            invoice_id: Invoice ID for audit logging
            
        Returns:
            Extracted invoice data
        """
        try:
            logger.info(f"Starting invoice extraction from {file_path}")
            
            # Extract text from PDF
            text_content = self.extract_text_from_pdf(file_path)
            
            # If no text extracted, try OCR
            if not text_content or len(text_content.strip()) < 50:
                logger.info("No text extracted, attempting OCR...")
                text_content = self.extract_text_with_ocr(file_path)
            
            if not text_content or len(text_content.strip()) < 50:
                return {"error": "Failed to extract text from PDF - document may be empty or corrupted"}
            
            # Parse invoice fields using GROQ
            invoice_data = self.parse_invoice_with_groq(text_content)
            
            # Check for duplicate invoice
            duplicate_check = self.check_duplicate_invoice(invoice_data.get("invoice_number"))
            if duplicate_check["is_duplicate"]:
                from agents.exception_handler import exception_handler
                exception_details = exception_handler.get_exception_details("duplicate_invoice")
                
                # Build detailed duplicate message
                duplicate_msg = f"Duplicate invoice detected: Invoice #{duplicate_check.get('existing_invoice_number', 'N/A')}"
                if duplicate_check.get('vendor_name'):
                    duplicate_msg += f" from {duplicate_check['vendor_name']}"
                duplicate_msg += f" (Status: {duplicate_check.get('existing_status', 'unknown')})"
                if duplicate_check.get('created_at'):
                    duplicate_msg += f" - Created: {duplicate_check['created_at']}"
                
                logger.warning(duplicate_msg)
                
                if invoice_id:
                    audit_mcp.log_action(
                        id=invoice_id,
                        agent_name=self.name,
                        action="duplicate_detected",
                        reasoning=duplicate_msg,
                        outcome="rejected"
                    )
                
                return {
                    "success": False,
                    "error": "duplicate_invoice",
                    "invoice_data": invoice_data,
                    "duplicate_info": duplicate_check,
                    "exception_reason": duplicate_msg,
                    "action_required": exception_details["action_required"]
                }
            
            # Validate extracted fields
            validation = self.validate_fields(invoice_data)
            
            if not validation["valid"]:
                logger.warning(f"Validation failed: {validation['errors']}")
            
            result = {
                "success": True,
                "invoice_data": invoice_data,
                "validation": validation,
                "confidence": invoice_data.get("confidence", 0.0),
                "file_path": file_path
            }
            
            # Log to audit
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="document_parsed",
                    reasoning=f"Successfully extracted invoice data with {invoice_data.get('confidence', 0)*100:.1f}% confidence",
                    outcome="success",
                    metadata={"file_path": file_path, "validation": validation}
                )
            
            logger.info(f"Invoice extraction completed successfully")
            return result
            
        except Exception as e:
            logger.error(f"Error extracting invoice: {str(e)}")
            
            if invoice_id:
                audit_mcp.log_action(
                    id=invoice_id,
                    agent_name=self.name,
                    action="document_parse_failed",
                    reasoning=f"Failed to extract invoice data: {str(e)}",
                    outcome="error"
                )
            
            return {"error": str(e)}
    
    def extract_text_from_pdf(self, file_path: str) -> str:
        """
        Extract text content from PDF using pdfplumber
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text content
        """
        try:
            text_content = ""
            
            with pdfplumber.open(file_path) as pdf:
                for page in pdf.pages:
                    text = page.extract_text()
                    if text:
                        text_content += text + "\n"
            
            logger.info(f"Extracted {len(text_content)} characters from PDF")
            return text_content
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
    
    def extract_text_with_ocr(self, file_path: str) -> str:
        """
        Extract text from PDF using OCR (for image-based PDFs)
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            Extracted text content
        """
        try:
            import pytesseract
            from PIL import Image
            from pdf2image import convert_from_path
            
            # Set Tesseract path
            pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
            
            logger.info("Converting PDF to images for OCR...")
            
            # Convert PDF to images
            images = convert_from_path(file_path)
            
            text_content = ""
            for i, image in enumerate(images):
                logger.info(f"Running OCR on page {i+1}...")
                # Extract text using Tesseract OCR
                text = pytesseract.image_to_string(image)
                if text:
                    text_content += text + "\n"
            
            logger.info(f"OCR extracted {len(text_content)} characters from PDF")
            return text_content
            
        except ImportError as e:
            logger.error(f"OCR dependencies not installed: {str(e)}")
            logger.error("Install with: pip install pytesseract pdf2image")
            logger.error("Also install Tesseract OCR: https://github.com/tesseract-ocr/tesseract")
            return ""
        except Exception as e:
            logger.error(f"Error extracting text with OCR: {str(e)}")
            return ""
            return ""
    
    def parse_invoice_with_groq(self, text_content: str) -> Dict[str, Any]:
        """
        Parse invoice fields using GROQ Llama AI
        
        Args:
            text_content: Extracted text from PDF
            
        Returns:
            Parsed invoice data
        """
        try:
            if not self.client:
                # Fallback: basic regex parsing
                return self._fallback_parse(text_content)
            
            prompt = f"""
You are an expert invoice parser. Extract the following information from this invoice text:

1. Invoice Number
2. Invoice Date (format: YYYY-MM-DD)
3. Due Date (format: YYYY-MM-DD)
4. Vendor Name
5. Vendor Email
6. Vendor GSTIN (if available)
7. Vendor PAN (if available)
8. Line Items (array of items with: item name, code, quantity, unit price, total)
9. Subtotal
10. Tax Amount
11. Total Amount
12. PO Number (if referenced)

Return the data as a JSON object with these exact keys:
- invoice_number
- invoice_date
- due_date
- vendor_name
- vendor_email
- vendor_gstin
- vendor_pan
- line_items (array)
- subtotal
- tax_amount
- total
- po_number
- confidence (0.0 to 1.0 - your confidence in the extraction)

Invoice Text:
{text_content}

Return ONLY the JSON object, no other text.
"""
            
            response = self.client.chat.completions.create(
                model=self.groq_model,
                messages=[
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,
                max_tokens=2000
            )
            
            # Extract JSON from response
            response_text = response.choices[0].message.content
            
            # Try to parse JSON
            try:
                # Remove markdown code blocks if present
                if "```json" in response_text:
                    response_text = response_text.split("```json")[1].split("```")[0]
                elif "```" in response_text:
                    response_text = response_text.split("```")[1].split("```")[0]
                
                invoice_data = json.loads(response_text.strip())
                logger.info("Successfully parsed invoice with GROQ Llama")
                return invoice_data
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse GROQ response as JSON: {str(e)}")
                return self._fallback_parse(text_content)
            
        except Exception as e:
            logger.error(f"Error parsing with GROQ: {str(e)}")
            return self._fallback_parse(text_content)
    
    def _fallback_parse(self, text_content: str) -> Dict[str, Any]:
        """
        Fallback parsing method using basic regex
        
        Args:
            text_content: Text content to parse
            
        Returns:
            Basic parsed data
        """
        import re
        
        invoice_data = {
            "invoice_number": None,
            "invoice_date": None,
            "due_date": None,
            "vendor_name": None,
            "vendor_email": None,
            "vendor_gstin": None,
            "vendor_pan": None,
            "line_items": [],
            "subtotal": 0.0,
            "tax_amount": 0.0,
            "total": 0.0,
            "po_number": None,
            "confidence": 0.3
        }
        
        # Extract invoice number
        inv_match = re.search(r'Invoice\s*(?:Number|No|#)?\s*:?\s*([A-Z0-9\-]+)', text_content, re.IGNORECASE)
        if inv_match:
            invoice_data["invoice_number"] = inv_match.group(1)
        
        # Extract vendor name - look for common patterns
        vendor_patterns = [
            r'(?:From|Vendor|Supplier|Company)\s*:?\s*([A-Za-z\s&\.]+?)(?:\n|$)',
            r'^([A-Za-z\s&\.]+?)\s*(?:Invoice|INVOICE)',
            r'([A-Za-z\s&\.]+?)\s*(?:Pvt|Ltd|Inc|LLC)'
        ]
        for pattern in vendor_patterns:
            vendor_match = re.search(pattern, text_content, re.MULTILINE | re.IGNORECASE)
            if vendor_match:
                vendor_name = vendor_match.group(1).strip()
                if len(vendor_name) > 3:  # Avoid single letters
                    invoice_data["vendor_name"] = vendor_name
                    break
        
        # Extract GSTIN
        gstin_match = re.search(r'GSTIN?\s*:?\s*([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1})', text_content, re.IGNORECASE)
        if gstin_match:
            invoice_data["vendor_gstin"] = gstin_match.group(1)
        
        # Extract PAN
        pan_match = re.search(r'PAN\s*:?\s*([A-Z]{5}[0-9]{4}[A-Z]{1})', text_content, re.IGNORECASE)
        if pan_match:
            invoice_data["vendor_pan"] = pan_match.group(1)
        
        # Extract email
        email_match = re.search(r'[\w\.-]+@[\w\.-]+\.\w+', text_content)
        if email_match:
            invoice_data["vendor_email"] = email_match.group(0)
        
        # Extract dates
        date_pattern = r'\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}-\d{2}-\d{4}'
        dates = re.findall(date_pattern, text_content)
        if dates:
            invoice_data["invoice_date"] = dates[0]
            if len(dates) > 1:
                invoice_data["due_date"] = dates[1]
        
        # Extract total amount
        total_patterns = [
            r'Total\s*(?:Amount)?\s*:?\s*₹?\s*([\d,]+\.?\d*)',
            r'Grand\s*Total\s*:?\s*₹?\s*([\d,]+\.?\d*)',
            r'Amount\s*Due\s*:?\s*₹?\s*([\d,]+\.?\d*)'
        ]
        for pattern in total_patterns:
            total_match = re.search(pattern, text_content, re.IGNORECASE)
            if total_match:
                invoice_data["total"] = float(total_match.group(1).replace(',', ''))
                break
        
        # Extract PO number
        po_match = re.search(r'PO\s*(?:Number|No|#)?\s*:?\s*([A-Z0-9\-]+)', text_content, re.IGNORECASE)
        if po_match:
            invoice_data["po_number"] = po_match.group(1)
        
        logger.info(f"Used fallback parsing method - extracted vendor: {invoice_data.get('vendor_name')}")
        return invoice_data
    
    def validate_fields(self, invoice_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate extracted invoice fields
        
        Args:
            invoice_data: Extracted invoice data
            
        Returns:
            Validation result
        """
        errors = []
        warnings = []
        
        # Required fields
        required_fields = ["invoice_number", "invoice_date", "vendor_name", "total"]
        
        for field in required_fields:
            if not invoice_data.get(field):
                errors.append(f"Missing required field: {field}")
        
        # Validate invoice number format
        if invoice_data.get("invoice_number"):
            inv_num = invoice_data["invoice_number"]
            if len(inv_num) < 3:
                warnings.append("Invoice number seems too short")
        
        # Validate dates
        if invoice_data.get("invoice_date"):
            try:
                datetime.strptime(invoice_data["invoice_date"], "%Y-%m-%d")
            except ValueError:
                errors.append("Invalid invoice date format (expected YYYY-MM-DD)")
        
        # Validate total amount
        if invoice_data.get("total"):
            try:
                total = float(invoice_data["total"])
                if total <= 0:
                    errors.append("Total amount must be positive")
            except (ValueError, TypeError):
                errors.append("Invalid total amount format")
        
        # Validate line items
        if invoice_data.get("line_items"):
            if not isinstance(invoice_data["line_items"], list):
                errors.append("Line items must be an array")
            elif len(invoice_data["line_items"]) == 0:
                warnings.append("No line items found")
        
        # Validate GSTIN format (if present)
        if invoice_data.get("vendor_gstin"):
            gstin = invoice_data["vendor_gstin"]
            if len(gstin) != 15:
                warnings.append("GSTIN should be 15 characters")
        
        # Validate PAN format (if present)
        if invoice_data.get("vendor_pan"):
            pan = invoice_data["vendor_pan"]
            if len(pan) != 10:
                warnings.append("PAN should be 10 characters")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    def check_duplicate_invoice(self, invoice_number: str) -> Dict[str, Any]:
        """
        Check if invoice number already exists in the database
        
        Args:
            invoice_number: Invoice number to check
            
        Returns:
            Dictionary with is_duplicate flag and existing invoice details
        """
        try:
            if not invoice_number:
                return {"is_duplicate": False}
            
            from sqlalchemy import text
            from db.database import get_db_context
            
            with get_db_context() as db:
                query = text("""
                    SELECT i.id, i.invoice_id, i.status, i.created_at, i.vendor_id, v.name as vendor_name
                    FROM invoices i
                    LEFT JOIN vendors v ON i.vendor_id = v.vendor_id
                    WHERE i.invoice_id = :invoice_number
                    LIMIT 1
                """)
                
                result = db.execute(query, {"invoice_number": invoice_number}).fetchone()
                
                if result:
                    return {
                        "is_duplicate": True,
                        "existing_id": result[0],
                        "existing_invoice_number": result[1],
                        "existing_status": result[2],
                        "created_at": result[3].isoformat() if result[3] else None,
                        "vendor_id": result[4],
                        "vendor_name": result[5] or "Unknown"
                    }
                
                return {"is_duplicate": False}
                
        except Exception as e:
            logger.error(f"Error checking duplicate invoice: {str(e)}")
            return {"is_duplicate": False, "error": str(e)}
    
    def structure_line_items(self, line_items: list) -> Dict[str, Any]:
        """
        Structure and validate line items
        
        Args:
            line_items: Raw line items data
            
        Returns:
            Structured line items
        """
        structured_items = []
        total_amount = 0.0
        
        for item in line_items:
            if isinstance(item, dict):
                structured_item = {
                    "item": item.get("item", ""),
                    "code": item.get("code", ""),
                    "quantity": item.get("quantity", 0),
                    "unit_price": item.get("unit_price", 0.0),
                    "total": item.get("total", 0.0)
                }
                
                # Calculate total if not provided
                if not structured_item["total"] and structured_item["quantity"] and structured_item["unit_price"]:
                    structured_item["total"] = structured_item["quantity"] * structured_item["unit_price"]
                
                structured_items.append(structured_item)
                total_amount += structured_item["total"]
        
        return {
            "line_items": structured_items,
            "item_count": len(structured_items),
            "calculated_total": total_amount
        }


# Singleton instance
parser_agent = DocumentParserAgent()

# Made with Bob
