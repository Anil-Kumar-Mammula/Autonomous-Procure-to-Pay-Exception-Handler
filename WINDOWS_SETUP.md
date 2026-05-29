# 🪟 Windows Setup Guide

Complete setup guide for Windows users.

## Prerequisites

### 1. Install PostgreSQL

Download and install PostgreSQL from: https://www.postgresql.org/download/windows/

**Important:** During installation:
- Remember your postgres user password
- Keep default port 5432
- Check "Add PostgreSQL to PATH" option

### 2. Install Python

Download Python 3.10+ from: https://www.python.org/downloads/

**Important:** During installation:
- ✅ Check "Add Python to PATH"
- ✅ Check "Install pip"

### 3. Verify Installations

Open PowerShell or Command Prompt and verify:

```powershell
# Check Python
python --version
# Should show: Python 3.10.x or higher

# Check pip
pip --version

# Check PostgreSQL
psql --version
# Should show: psql (PostgreSQL) 15.x or higher
```

If `psql` is not recognized, add PostgreSQL to PATH:
1. Search "Environment Variables" in Windows
2. Edit "Path" in System Variables
3. Add: `C:\Program Files\PostgreSQL\15\bin` (adjust version number)
4. Restart PowerShell/CMD

## 🚀 Quick Setup (Automated)

### Option 1: Run Setup Script

```powershell
# Run the automated setup script
.\setup_windows.bat
```

This will:
- ✅ Check prerequisites
- ✅ Create directories
- ✅ Install Python dependencies
- ✅ Create database
- ✅ Run schema and seed data
- ✅ Configure .env file

### Option 2: Manual Setup

If the script doesn't work, follow these steps:

#### Step 1: Install Dependencies

```powershell
pip install -r requirements.txt
```

#### Step 2: Create .env File

```powershell
copy .env.example .env
```

Edit `.env` file with Notepad and add:
```
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/p2p_erp
GROQ_API_KEY=your_groq_key_here
```

#### Step 3: Setup Database

**Using pgAdmin (GUI):**
1. Open pgAdmin
2. Right-click "Databases" → Create → Database
3. Name: `p2p_erp`
4. Click Save
5. Right-click `p2p_erp` → Query Tool
6. Open and execute `db/schema.sql`
7. Open and execute `db/seed_data.sql`

**Using Command Line:**

```powershell
# Set your PostgreSQL password
$env:PGPASSWORD="your_postgres_password"

# Create database
psql -U postgres -c "CREATE DATABASE p2p_erp;"

# Run schema
psql -U postgres -d p2p_erp -f db\schema.sql

# Load seed data
psql -U postgres -d p2p_erp -f db\seed_data.sql
```

## 🔑 Get GROQ API Key

1. Visit: https://console.groq.com
2. Sign up (FREE!)
3. Go to "API Keys"
4. Create new key
5. Copy the key (starts with `gsk_`)
6. Add to `.env` file:
   ```
   GROQ_API_KEY=gsk_your_key_here
   ```

## ▶️ Run the Application

```powershell
python main.py
```

You should see:
```
INFO:     Started server process
INFO:     Uvicorn running on http://0.0.0.0:8000
```

## 🌐 Access Dashboard

### Option 1: Direct File
1. Navigate to `frontend` folder
2. Double-click `dashboard.html`

### Option 2: Local Server
```powershell
cd frontend
python -m http.server 8080
```
Then open: http://localhost:8080/dashboard.html

## 🧪 Test the System

### Test 1: Health Check

```powershell
curl http://localhost:8000/health
```

Or open in browser: http://localhost:8000/health

### Test 2: API Documentation

Open in browser: http://localhost:8000/docs

### Test 3: Upload Invoice

Use the dashboard or:
```powershell
curl -X POST http://localhost:8000/api/invoices/upload -F "file=@invoice.pdf"
```

## 🐛 Common Issues

### Issue 1: "psql is not recognized"

**Solution:**
1. Find PostgreSQL installation directory
   - Usually: `C:\Program Files\PostgreSQL\15\bin`
2. Add to PATH:
   - Windows Search → "Environment Variables"
   - Edit "Path" → New
   - Add: `C:\Program Files\PostgreSQL\15\bin`
3. Restart PowerShell/CMD

### Issue 2: "Permission denied" for PostgreSQL

**Solution:**
```powershell
# Run PowerShell as Administrator
# Or use pgAdmin GUI instead
```

### Issue 3: "Module not found" errors

**Solution:**
```powershell
# Reinstall dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### Issue 4: Port 8000 already in use

**Solution:**
Edit `.env` file:
```
API_PORT=8001
```

### Issue 5: Database connection error

**Solution:**
Check `.env` file has correct credentials:
```
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5432/p2p_erp
```

Test connection:
```powershell
psql -U postgres -d p2p_erp -c "SELECT 1;"
```

## 📝 Windows-Specific Tips

### Using PowerShell

PowerShell is recommended over CMD. To open:
- Press `Win + X`
- Select "Windows PowerShell"

### File Paths

Use backslashes in Windows:
```powershell
# Correct
python main.py
cd frontend\

# Also works (PowerShell)
cd frontend/
```

### Running Scripts

If you get "execution policy" error:
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Viewing Logs

```powershell
# View logs in real-time
Get-Content logs\p2p_agent.log -Wait

# Or use Notepad
notepad logs\p2p_agent.log
```

## 🎯 Quick Commands Reference

```powershell
# Start application
python main.py

# Install dependencies
pip install -r requirements.txt

# Check database
psql -U postgres -d p2p_erp -c "\dt"

# View logs
Get-Content logs\p2p_agent.log -Tail 50

# Test API
curl http://localhost:8000/health

# Stop application
Ctrl + C
```

## 📚 Additional Resources

- PostgreSQL Windows Guide: https://www.postgresql.org/docs/current/tutorial-install.html
- Python Windows Guide: https://docs.python.org/3/using/windows.html
- GROQ Documentation: https://console.groq.com/docs

## 🆘 Still Having Issues?

1. Check all prerequisites are installed
2. Verify PATH variables are set
3. Try running PowerShell as Administrator
4. Check firewall isn't blocking ports 8000 or 5432
5. Review error messages in logs

## ✅ Verification Checklist

Before running the application, verify:

- [ ] Python 3.10+ installed and in PATH
- [ ] PostgreSQL installed and in PATH
- [ ] pip working (`pip --version`)
- [ ] Dependencies installed (`pip list | findstr fastapi`)
- [ ] Database created (`psql -U postgres -l | findstr p2p_erp`)
- [ ] .env file configured with GROQ_API_KEY
- [ ] Ports 8000 and 5432 available

---

**You're all set! Run `python main.py` and start processing invoices! 🚀**