# 🚀 Quick Start Guide

Get the P2P Exception Handler running in 5 minutes!

## Prerequisites Check

- [ ] Python 3.10+ installed
- [ ] PostgreSQL 14+ installed and running
- [ ] GROQ API key (get FREE from https://console.groq.com/)

## Step-by-Step Setup

### 1. Run Setup Script

```bash
python setup.py
```

This will:
- Create necessary directories
- Create .env file from template
- Optionally install dependencies

### 2. Configure Environment

Edit `.env` file with your credentials:

```bash
# Minimum required configuration
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/p2p_erp
GROQ_API_KEY=gsk_YOUR_KEY_HERE
```

### 3. Setup Database

```bash
# Create database
createdb p2p_erp

# Run schema
psql -d p2p_erp -f db/schema.sql

# Load sample data
psql -d p2p_erp -f db/seed_data.sql
```

**Windows users:** Use pgAdmin or run:
```powershell
& "C:\Program Files\PostgreSQL\14\bin\createdb.exe" p2p_erp
& "C:\Program Files\PostgreSQL\14\bin\psql.exe" -d p2p_erp -f db/schema.sql
& "C:\Program Files\PostgreSQL\14\bin\psql.exe" -d p2p_erp -f db/seed_data.sql
```

### 4. Start the Application

```bash
python main.py
```

You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://0.0.0.0:8000
```

### 5. Open Dashboard

Open `frontend/dashboard.html` in your browser, or serve it:

```bash
cd frontend
python -m http.server 8080
```

Then open: http://localhost:8080/dashboard.html

## 🧪 Test the System

### Test 1: Health Check

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "timestamp": "2024-...",
  "service": "P2P Exception Handler"
}
```

### Test 2: Upload Sample Invoice

Create a simple test PDF or use the dashboard to upload any PDF file.

Via API:
```bash
curl -X POST http://localhost:8000/api/invoices/upload \
  -F "file=@your_invoice.pdf"
```

Expected response:
```json
{
  "success": true,
  "message": "Invoice uploaded successfully and processing started",
  "invoice_id": 1234567890,
  "processing_started": true
}
```

### Test 3: Check Processing Status

```bash
curl http://localhost:8000/api/invoices/1234567890/status
```

### Test 4: View Exception Queue

```bash
curl http://localhost:8000/api/exceptions/queue
```

### Test 5: View Statistics

```bash
curl http://localhost:8000/api/statistics
```

## 📊 Understanding the Dashboard

The dashboard shows:

1. **Statistics Cards**
   - Total Invoices processed
   - Auto-Approved count
   - Exceptions detected
   - Escalated cases

2. **Upload Section**
   - Drag & drop invoice PDFs
   - Real-time processing feedback

3. **Exception Queue**
   - Active exceptions requiring attention
   - Severity levels (Critical, High, Medium, Low)
   - SLA deadlines
   - Assigned reviewers

## 🔍 Monitoring Agent Activity

### View Audit Trail

```bash
curl http://localhost:8000/api/invoices/{invoice_id}/audit
```

This shows the complete decision-making process:
- Parser Agent extraction
- ERP Agent matching
- Classifier Agent scoring
- Resolution Agent actions

### Check Logs

```bash
tail -f logs/p2p_agent.log
```

## 🎯 Sample Scenarios

### Scenario 1: Clean Invoice (Auto-Approved)

Upload an invoice that matches existing PO and GRN data:
- Parser extracts fields
- ERP matcher finds matching PO/GRN
- Classifier determines no exceptions
- Resolution agent auto-approves
- Invoice posted to ERP

### Scenario 2: Price Variance (Supplier Contact)

Upload invoice with 3% price difference:
- Parser extracts fields
- ERP matcher detects variance
- Classifier scores as medium severity
- Resolution agent emails supplier
- Invoice on hold pending response

### Scenario 3: High-Value Exception (Escalation)

Upload invoice > ₹100,000 with issues:
- Parser extracts fields
- ERP matcher finds exception
- Classifier scores as high severity
- Resolution agent escalates to Slack
- Manager receives alert with details

## 🐛 Troubleshooting

### Database Connection Error

```
Error: could not connect to server
```

**Solution:** Ensure PostgreSQL is running:
```bash
# Linux/Mac
sudo systemctl status postgresql

# Windows
# Check Services app for PostgreSQL service
```

### Import Errors

```
ModuleNotFoundError: No module named 'fastapi'
```

**Solution:** Install dependencies:
```bash
pip install -r requirements.txt
```

### GROQ API Error

```
Error: Invalid API key
```

**Solution:** Check your `.env` file has valid `GROQ_API_KEY`. Get a free key at https://console.groq.com

### Port Already in Use

```
Error: [Errno 48] Address already in use
```

**Solution:** Change port in `.env`:
```
API_PORT=8001
```

## 📚 Next Steps

1. **Customize Policies**
   - Edit `policy_rules` table in database
   - Adjust tolerance thresholds
   - Configure approval chains

2. **Add Real Vendors**
   - Insert your vendor data into `vendors` table
   - Add purchase orders
   - Record goods receipts

3. **Configure Email**
   - Set up Gmail app password
   - Update `.env` with credentials
   - Test supplier communications

4. **Setup Slack**
   - Create Slack app
   - Get bot token
   - Configure channel for alerts

5. **Integrate with ERP**
   - Replace mock ERP MCP with real ERP connector
   - Map fields to your ERP schema
   - Test data synchronization

## 🎓 Demo Tips for Hackathon

1. **Start with Dashboard** - Show real-time monitoring
2. **Upload Test Invoice** - Demonstrate drag & drop
3. **Explain Agent Flow** - Walk through each agent's role
4. **Show Audit Trail** - Highlight transparency
5. **Demonstrate Exception Handling** - Show different scenarios
6. **Highlight Automation** - Emphasize zero-touch processing

## 💡 Pro Tips

- Use the seed data to understand the system
- Check audit logs to debug issues
- Monitor the exception queue regularly
- Test different invoice scenarios
- Customize policies for your use case

## 🆘 Need Help?

- Check `README.md` for detailed documentation
- Review agent code in `agents/` directory
- Examine MCP servers in `mcp_servers/` directory
- Look at database schema in `db/schema.sql`

---

**Happy Hacking! 🚀**