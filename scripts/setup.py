#!/usr/bin/env python3
"""
Setup Script for Unified MCP Project

This script helps set up the project by:
- Creating necessary directories
- Installing dependencies
- Setting up environment variables
- Validating the installation
"""

import os
import sys
import subprocess
import shutil
from pathlib import Path
import json

def print_banner():
    """Print setup banner."""
    print("🌟" * 30)
    print("  UNIFIED MCP PROJECT SETUP")
    print("🌟" * 30)
    print()

def check_python_version():
    """Check if Python version is compatible."""
    print("🐍 Checking Python version...")
    
    if sys.version_info < (3, 8):
        print("❌ Error: Python 3.8 or higher is required")
        print(f"   Current version: {sys.version}")
        return False
    
    print(f"✅ Python {sys.version.split()[0]} detected")
    return True

def check_package_manager():
    """Check if uv package manager is available."""
    print("📦 Checking package manager...")
    
    # Check for uv first
    if shutil.which("uv"):
        print("✅ uv package manager found")
        return "uv"
    
    # Fall back to pip
    if shutil.which("pip"):
        print("✅ pip package manager found (uv recommended but pip will work)")
        return "pip"
    
    print("❌ Error: No package manager found (pip or uv required)")
    return None

def create_directories():
    """Create necessary project directories."""
    print("📁 Creating project structure...")
    
    project_root = Path(__file__).parent.parent
    directories = [
        project_root / "server",
        project_root / "client", 
        project_root / "frontend",
        project_root / "config",
        project_root / "scripts",
        project_root / "logs"
    ]
    
    for directory in directories:
        directory.mkdir(exist_ok=True)
        print(f"   ✅ {directory.name}/")
    
    return project_root

def install_dependencies(package_manager, project_root):
    """Install required dependencies."""
    print(f"⚙️  Installing dependencies using {package_manager}...")
    
    requirements_file = project_root / "requirements.txt"
    
    if not requirements_file.exists():
        print(f"❌ Error: requirements.txt not found at {requirements_file}")
        return False
    
    try:
        if package_manager == "uv":
            # Use uv to install dependencies
            cmd = ["uv", "add", "--requirements", str(requirements_file)]
        else:
            # Use pip to install dependencies
            cmd = ["pip", "install", "-r", str(requirements_file)]
        
        print(f"   Running: {' '.join(cmd)}")
        result = subprocess.run(cmd, cwd=project_root, check=True, capture_output=True, text=True)
        
        print("✅ Dependencies installed successfully")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Error installing dependencies: {e}")
        print(f"   stdout: {e.stdout}")
        print(f"   stderr: {e.stderr}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

def setup_environment_file(project_root):
    """Set up the .env file."""
    print("🔧 Setting up environment configuration...")
    
    env_file = project_root / ".env"
    env_example = project_root / ".env.example"
    
    if env_file.exists():
        print("   ✅ .env file already exists")
        return True
    
    if env_example.exists():
        # Copy example to .env
        shutil.copy(env_example, env_file)
        print("   ✅ Created .env from .env.example")
    else:
        # Create basic .env file
        env_content = """# API Keys (replace with your actual keys)
ANTHROPIC_API_KEY=your_anthropic_api_key_here
SERPER_API_KEY=your_serper_api_key_here
OPENWEATHER_API_KEY=your_openweather_api_key_here

# Optional Settings
DEBUG=false
LOG_LEVEL=INFO
"""
        env_file.write_text(env_content)
        print("   ✅ Created basic .env file")
    
    print("   ⚠️  Please edit .env file with your actual API keys")
    return True

def validate_installation(project_root):
    """Validate that the installation was successful."""
    print("🔍 Validating installation...")
    
    # Check that all required files exist
    required_files = [
        "server/main.py",
        "client/api.py", 
        "client/mcp_client.py",
        "frontend/streamlit_app.py",
        "scripts/run_all.py",
        "requirements.txt",
        ".env"
    ]
    
    missing_files = []
    for file_path in required_files:
        full_path = project_root / file_path
        if not full_path.exists():
            missing_files.append(file_path)
        else:
            print(f"   ✅ {file_path}")
    
    if missing_files:
        print("   ❌ Missing files:")
        for file_path in missing_files:
            print(f"      - {file_path}")
        return False
    
    # Try importing key packages
    packages_to_test = [
        "mcp",
        "fastapi", 
        "streamlit",
        "httpx",
        "anthropic"
    ]
    
    print("   Testing package imports...")
    failed_imports = []
    
    for package in packages_to_test:
        try:
            __import__(package)
            print(f"   ✅ {package}")
        except ImportError:
            failed_imports.append(package)
            print(f"   ❌ {package}")
    
    if failed_imports:
        print("   ❌ Failed to import packages:")
        for package in failed_imports:
            print(f"      - {package}")
        return False
    
    print("✅ Installation validated successfully!")
    return True

def print_next_steps(project_root):
    """Print next steps for the user."""
    print("\n🎉 Setup complete! Next steps:")
    print("-" * 50)
    
    print("1. 📝 Configure API Keys:")
    print(f"   Edit {project_root}/.env with your actual API keys:")
    print("   - ANTHROPIC_API_KEY (required for Claude)")
    print("   - SERPER_API_KEY (optional, for web search)")
    print("   - OPENWEATHER_API_KEY (optional, for weather data)")
    print()
    
    print("2. 🚀 Run the application:")
    print("   Option A - Run all components:")
    print(f"   python {project_root}/scripts/run_all.py")
    print()
    print("   Option B - Run components separately:")
    print(f"   python {project_root}/scripts/run_server.py")
    print(f"   python {project_root}/scripts/run_client.py")
    print(f"   streamlit run {project_root}/frontend/streamlit_app.py")
    print()
    
    print("3. 🌐 Access the application:")
    print("   - Streamlit UI: http://localhost:8501")
    print("   - API Backend: http://localhost:8000")
    print("   - API Docs: http://localhost:8000/docs")
    print()
    
    print("4. 🔧 Optional - Claude Desktop Integration:")
    print(f"   See {project_root}/config/claude_config.json for setup instructions")
    print()
    
    print("Need help? Check the README.md file for detailed instructions.")
    print("🌟" * 50)

def main():
    """Main setup function."""
    print_banner()
    
    # Run setup steps
    steps = [
        ("Check Python version", check_python_version, []),
        ("Check package manager", check_package_manager, []),
        ("Create directories", create_directories, []),
    ]
    
    project_root = None
    package_manager = None
    
    # Execute initial steps
    for step_name, step_func, args in steps:
        result = step_func(*args)
        if step_name == "Check package manager":
            if not result:
                return 1
            package_manager = result
        elif step_name == "Create directories":
            project_root = result
        elif not result:
            return 1
    
    # Continue with steps that need project_root and package_manager
    remaining_steps = [
        ("Install dependencies", install_dependencies, [package_manager, project_root]),
        ("Setup environment file", setup_environment_file, [project_root]),
        ("Validate installation", validate_installation, [project_root])
    ]
    
    for step_name, step_func, args in remaining_steps:
        if not step_func(*args):
            print(f"\n❌ Setup failed at step: {step_name}")
            return 1
    
    # Print success and next steps
    print_next_steps(project_root)
    return 0

if __name__ == "__main__":
    sys.exit(main())