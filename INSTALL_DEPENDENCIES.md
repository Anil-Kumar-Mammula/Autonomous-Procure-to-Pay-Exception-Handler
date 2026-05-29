# 📦 Installing Dependencies

## Quick Fix

You need to install the Python packages before running the application.

### Step 1: Install Dependencies

```powershell
pip install -r requirements.txt
```

This will install all required packages including:
- fastapi
- uvicorn
- loguru
- groq
- langchain
- langgraph
- sqlalchemy
- and many more...

### Step 2: Verify Installation

```powershell
# Check if loguru is installed
pip show loguru

# List all installed packages
pip list
```

### Step 3: Run Application

```powershell
python main.py
```

## If Installation Fails

### Option 1: Upgrade pip first

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Option 2: Install packages one by one

If bulk installation fails, install key packages individually:

```powershell
# Core packages
pip install fastapi uvicorn loguru

# LangChain & GROQ
pip install langchain langgraph groq

# Database
pip install sqlalchemy psycopg2-binary

# Document processing
pip install pdfplumber pypdf2

# Others
pip install python-dotenv pydantic slack-sdk
```

### Option 3: Use Virtual Environment (Recommended)

```powershell
# Create virtual environment
python -m venv venv

# Activate it
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Run application
python main.py
```

## Common Issues

### Issue: "pip is not recognized"

**Solution:**
```powershell
python -m pip install -r requirements.txt
```

### Issue: "Permission denied"

**Solution:**
Run PowerShell as Administrator or use:
```powershell
pip install --user -r requirements.txt
```

### Issue: "No matching distribution found"

**Solution:**
Check Python version:
```powershell
python --version
# Should be 3.10 or higher
```

If lower, upgrade Python from: https://www.python.org/downloads/

### Issue: Specific package fails

**Solution:**
Skip that package and install others:
```powershell
# Install without the failing package
pip install fastapi uvicorn loguru langchain langgraph groq sqlalchemy psycopg2-binary pdfplumber python-dotenv pydantic
```

## Verify Everything Works

After installation, test imports:

```powershell
python -c "import fastapi; import loguru; import groq; print('All imports successful!')"
```

If you see "All imports successful!", you're ready to run:

```powershell
python main.py
```

## Quick Installation Script

Save this as `install.bat`:

```batch
@echo off
echo Installing dependencies...
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo Installation complete!
echo Run: python main.py
pause
```

Then run:
```powershell
.\install.bat
```

---

**After installing dependencies, run `python main.py` to start the application! 🚀**