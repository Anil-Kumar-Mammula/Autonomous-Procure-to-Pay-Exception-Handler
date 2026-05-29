# 🤖 Autonomous Procure-to-Pay Exception Handler

An intelligent multi-agent system that autonomously handles invoice exceptions in the Procure-to-Pay (P2P) pipeline using LangGraph orchestration, MCP servers, and AI-powered decision making.

## 🎯 Overview

This system monitors the P2P pipeline, detects invoice anomalies, routes exceptions, negotiates resolutions with suppliers via email, and closes the loop — **without human involvement for routine cases**.

### Key Features

- **Multi-Agent Orchestration**: LangGraph-based workflow with specialized sub-agents
- **Intelligent Document Parsing**: Claude AI-powered invoice extraction
- **Automated ERP Matching**: Three-way match (PO-GRN-Invoice) with tolerance checking
- **Exception Classification**: AI-driven severity scoring and action recommendation
- **Autonomous Resolution**: Auto-approval, supplier communication, or escalation
- **MCP Integration**: Custom Model Context Protocol servers for ERP, Email, Slack, Policy, and Audit
- **Real-time Dashboard**: Web-based monitoring and exception queue management

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     INPUT LAYER                              │
├─────────────────────────────────────────────────────────────┤
│  • Invoice Upload (PDF/EDI) → FastAPI Endpoint              │
│  • Supplier Email Reply → Webhook                            │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│              ORCHESTRATOR AGENT (LangGraph)                  │
├─────────────────────────────────────────────────────────────┤
│  Coordinates workflow, maintains state, makes decisions      │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                    SUB-AGENTS                                │
├─────────────────────────────────────────────────────────────┤
│  1. Parser Agent      → Extract invoice data (Claude AI)    │
│  2. ERP Matcher Agent → PO/GRN matching, 3-way match        │
│  3. Classifier Agent  → Exception scoring, policy check     │
│  4. Resolution Agent  → Execute actions (approve/email/etc) │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                    MCP SERVERS                               │
├─────────────────────────────────────────────────────────────┤
│  • ERP MCP      → PostgreSQL mock ERP operations            │
│  • Email MCP    → Gmail/SMTP supplier communications        │
│  • Slack MCP    → Escalation alerts to AP managers          │
│  • Policy MCP   → Procurement policy rules                  │
│  • Audit MCP    → Immutable audit trail logging             │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│                    OUTPUT LAYER                              │
├─────────────────────────────────────────────────────────────┤
│  • ERP Write       → Approved invoices posted               │
│  • Email Send      → Supplier queries sent                  │
│  • Slack Alert     → Manager escalations                    │
│  • Dashboard Update → Real-time status                      │
└─────────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
p2p-agent/
├── main.py                      # FastAPI application entry point
├── orchestrator.py              # LangGraph orchestrator agent
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variables template
├── README.md                    # This file
│
├── agents/                      # Sub-agents
│   ├── parser_agent.py          # Document parsing (Claude AI)
│   ├── erp_agent.py             # ERP matching & 3-way match
│   ├── classifier_agent.py      # Exception classification
│   └── resolution_agent.py      # Resolution execution
│
├── mcp_servers/                 # MCP servers
│   ├── erp_mcp.py               # ERP operations (PostgreSQL)
│   ├── email_mcp.py             # Email communications
│   ├── slack_mcp.py             # Slack notifications
│   ├── policy_mcp.py            # Policy rules engine
│   └── audit_mcp.py             # Audit logging
│
├── db/                          # Database
│   ├── database.py              # SQLAlchemy configuration
│   ├── schema.sql               # Database schema (8 tables)
│   └── seed_data.sql            # Mock ERP data
│
├── frontend/                    # Web dashboard
│   └── dashboard.html           # Real-time monitoring UI
│
├── uploads/                     # Invoice file storage
└── logs/                        # Application logs
```

## 🗄️ Database Schema

### 8 Core Tables

1. **vendors** - Vendor master data (GSTIN, PAN, risk scores)
2. **purchase_orders** - PO details with line items
3. **goods_receipts** - GRN data with quality status
4. **invoices** - Invoice records with exception tracking
5. **policy_rules** - Procurement policy configuration
6. **audit_log** - Immutable audit trail
7. **exception_queue** - Active exceptions with SLA tracking
8. **supplier_comms** - Email communication history

## 🚀 Setup Instructions

### Prerequisites

- Python 3.10+
- PostgreSQL 14+
- GROQ API key (for Llama 3.1 AI) - Get free at https://console.groq.com
- Gmail account (for email MCP) - optional
- Slack workspace (for notifications) - optional

### 1. Clone and Setup Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Configure Environment Variables

```bash
# Copy example env file
cp .env.example .env

# Edit .env with your credentials
# Required:
DATABASE_URL=postgresql://postgres:password@localhost:5432/p2p_erp
GROQ_API_KEY=your_groq_api_key_here

# Optional:
GMAIL_USER=your_email@gmail.com
GMAIL_APP_PASSWORD=your_app_password
SLACK_BOT_TOKEN=xoxb-your-token
SLACK_CHANNEL_ID=C01234567890
```

### 3. Setup Database

```bash
# Create PostgreSQL database
createdb p2p_erp

# Run schema
psql -d p2p_erp -f db/schema.sql

# Load seed data
psql -d p2p_erp -f db/seed_data.sql
```

### 4. Run the Application

```bash
# Start FastAPI server
python main.py

# Server will start on http://localhost:8000
```

### 5. Access Dashboard

Open your browser and navigate to:
```
file:///path/to/frontend/dashboard.html
```

Or serve it with a simple HTTP server:
```bash
cd frontend
python -m http.server 8080
# Then open http://localhost:8080/dashboard.html
```

## 📊 API Endpoints

### Invoice Management

- `POST /api/invoices/upload` - Upload invoice PDF
- `GET /api/invoices/{invoice_id}/status` - Get processing status
- `GET /api/invoices/{invoice_id}/audit` - Get audit trail

### Webhooks

- `POST /api/webhooks/supplier-reply/{invoice_id}` - Supplier email response

### Monitoring

- `GET /api/statistics` - System-wide statistics
- `GET /api/exceptions/queue` - Current exception queue
- `GET /health` - Health check

## 🔄 End-to-End Flow

1. **Invoice Arrives** → Orchestrator wakes up
2. **Parser Agent** → Extracts fields via Claude AI
3. **ERP Agent** → Checks vendor, PO, GRN via ERP MCP
4. **Classifier Agent** → Scores exception severity via Policy MCP
5. **Resolution Agent** → Takes action:
   - ✅ **Auto-approve** → Posts to ERP
   - 📧 **Contact supplier** → Sends email via Email MCP
   - 🚨 **Escalate** → Alerts manager via Slack MCP
6. **Audit Log** → Every step logged via Audit MCP
7. **Dashboard** → Real-time updates

## 🎯 Exception Types Handled

- **Price Variance** - Invoice amount differs from PO
- **Quantity Mismatch** - Quantities don't match GRN
- **Missing PO** - No purchase order reference
- **Missing GRN** - Goods not received
- **Blocked Vendor** - Vendor is blocked in system
- **Duplicate Invoice** - Invoice already processed

## 🤖 Agent Capabilities

### Parser Agent
- PDF text extraction (pdfplumber)
- GROQ Llama 3.1 AI-powered field extraction
- Validation and confidence scoring
- Fallback regex parsing

### ERP Matcher Agent
- Vendor lookup by email/GSTIN
- PO and GRN retrieval
- Three-way match execution
- Tolerance checking against policies

### Classifier Agent
- Multi-factor severity scoring
- Policy rule evaluation
- Action recommendation
- Exception queue management

### Resolution Agent
- Auto-approval and ERP posting
- Supplier email drafting and sending
- Slack escalation with rich formatting
- Manual review queuing

## 📈 Policy Configuration

Policies are stored in the `policy_rules` table and control:

- **Tolerance thresholds** - Acceptable variance percentages
- **Auto-approve limits** - Maximum amounts for auto-approval
- **Escalation thresholds** - When to escalate to higher authority
- **Approval chains** - Required approvers by exception type

Example policy:
```json
{
  "category": "price_variance",
  "tolerance_pct": 5.0,
  "max_auto_approve": 50000.00,
  "escalation_threshold": 100000.00,
  "approval_chain": ["manager", "director", "cfo"]
}
```

## 🔐 Security Features

- Immutable audit trail for compliance
- Role-based approval chains
- Vendor risk scoring
- Blocked vendor enforcement
- Duplicate invoice detection

## 📝 Logging

All agent actions are logged to:
- **Console** - Real-time monitoring
- **File** - `logs/p2p_agent.log` (rotated)
- **Database** - `audit_log` table (immutable)

## 🧪 Testing

```bash
# Test invoice upload
curl -X POST http://localhost:8000/api/invoices/upload \
  -F "file=@sample_invoice.pdf"

# Check status
curl http://localhost:8000/api/invoices/1/status

# View audit trail
curl http://localhost:8000/api/invoices/1/audit
```

## 🎓 Hackathon Demo Script

1. **Show Dashboard** - Real-time monitoring
2. **Upload Invoice** - Drag & drop PDF
3. **Watch Processing** - Live agent handoffs
4. **View Audit Trail** - Complete decision history
5. **Check Exception Queue** - Active exceptions
6. **Demonstrate Auto-Approval** - Routine invoice
7. **Show Escalation** - High-value exception
8. **Supplier Email** - Automated communication

## 🚀 Future Enhancements

- [ ] Machine learning for better exception prediction
- [ ] Natural language supplier responses parsing
- [ ] Integration with real ERP systems (SAP, Oracle)
- [ ] Mobile app for manager approvals
- [ ] Advanced analytics and reporting
- [ ] Multi-currency support
- [ ] OCR for scanned invoices
- [ ] Blockchain audit trail

## 📄 License

MIT License - Feel free to use for your hackathon!

## 🤝 Contributing

This is a hackathon project. Contributions and improvements are welcome!

## 📧 Contact

For questions or demo requests, please reach out to the development team.

---

**Built with ❤️ for Finance Transformation Hackathon**

*Transforming Procure-to-Pay with AI-powered automation*