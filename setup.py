"""
Setup script for P2P Agent System
"""
import os
import sys
import subprocess
from pathlib import Path


def create_directories():
    """Create necessary directories"""
    directories = [
        "uploads",
        "logs",
        "agents",
        "mcp_servers",
        "db",
        "frontend"
    ]
    
    for directory in directories:
        Path(directory).mkdir(exist_ok=True)
        print(f"✓ Created directory: {directory}")


def check_python_version():
    """Check Python version"""
    if sys.version_info < (3, 10):
        print("❌ Python 3.10 or higher is required")
        sys.exit(1)
    print(f"✓ Python version: {sys.version.split()[0]}")


def install_dependencies():
    """Install Python dependencies"""
    print("\n📦 Installing dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✓ Dependencies installed successfully")
    except subprocess.CalledProcessError:
        print("❌ Failed to install dependencies")
        sys.exit(1)


def check_postgresql():
    """Check if PostgreSQL is available"""
    try:
        import psycopg2
        print("✓ PostgreSQL driver available")
    except ImportError:
        print("⚠️  PostgreSQL driver not found. Install with: pip install psycopg2-binary")


def create_env_file():
    """Create .env file from example if it doesn't exist"""
    if not os.path.exists(".env"):
        if os.path.exists(".env.example"):
            import shutil
            shutil.copy(".env.example", ".env")
            print("✓ Created .env file from .env.example")
            print("⚠️  Please edit .env file with your credentials")
        else:
            print("⚠️  .env.example not found")
    else:
        print("✓ .env file already exists")


def print_next_steps():
    """Print next steps for user"""
    print("\n" + "="*60)
    print("🎉 Setup completed successfully!")
    print("="*60)
    print("\n📋 Next steps:")
    print("\n1. Configure environment variables:")
    print("   - Edit .env file with your credentials")
    print("   - Required: DATABASE_URL, ANTHROPIC_API_KEY")
    print("   - Optional: Gmail, Slack credentials")
    
    print("\n2. Setup PostgreSQL database:")
    print("   createdb p2p_erp")
    print("   psql -d p2p_erp -f db/schema.sql")
    print("   psql -d p2p_erp -f db/seed_data.sql")
    
    print("\n3. Run the application:")
    print("   python main.py")
    
    print("\n4. Access the dashboard:")
    print("   Open frontend/dashboard.html in your browser")
    
    print("\n5. Test the API:")
    print("   curl http://localhost:8000/health")
    
    print("\n📚 For more information, see README.md")
    print("="*60 + "\n")


def main():
    """Main setup function"""
    print("="*60)
    print("🚀 P2P Agent System Setup")
    print("="*60 + "\n")
    
    check_python_version()
    create_directories()
    create_env_file()
    
    # Ask user if they want to install dependencies
    response = input("\n📦 Install Python dependencies? (y/n): ").lower()
    if response == 'y':
        install_dependencies()
    else:
        print("⏭️  Skipping dependency installation")
    
    check_postgresql()
    print_next_steps()


if __name__ == "__main__":
    main()

# Made with Bob
