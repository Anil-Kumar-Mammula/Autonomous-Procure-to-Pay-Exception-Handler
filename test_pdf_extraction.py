import pdfplumber
import os

pdf_path = './uploads/invoice_20260528_150420_Reliable Vendors Invoice.pdf'

if not os.path.exists(pdf_path):
    print(f"PDF file not found: {pdf_path}")
    print("Available files in uploads:")
    if os.path.exists('./uploads'):
        for f in os.listdir('./uploads'):
            print(f"  - {f}")
else:
    print(f"Testing PDF extraction from: {pdf_path}")
    try:
        with pdfplumber.open(pdf_path) as pdf:
            print(f"Number of pages: {len(pdf.pages)}")
            
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                print(f"\nPage {i+1}:")
                print(f"  Text length: {len(text) if text else 0} characters")
                if text:
                    print(f"  First 300 characters:")
                    print(f"  {text[:300]}")
                else:
                    print("  No text extracted - PDF might be image-based")
                    
    except Exception as e:
        print(f"Error: {str(e)}")

# Made with Bob
