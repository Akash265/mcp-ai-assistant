#!/usr/bin/env python3
"""
Run All Components

This script runs all components of the unified MCP project:
- MCP Server
- FastAPI Client Backend
- Streamlit Frontend

All components run in parallel using subprocess.
"""

import os
import sys
import subprocess
import threading
import signal
import time
from pathlib import Path

# Global process tracking
processes = []
shutdown_event = threading.Event()

def run_component(name, command, cwd=None):
    """Run a component in a separate process."""
    print(f"🚀 Starting {name}...")
    try:
        process = subprocess.Popen(
            command,
            cwd=cwd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            universal_newlines=True,
            bufsize=1
        )
        processes.append((name, process))
        
        # Stream output
        for line in process.stdout:
            if shutdown_event.is_set():
                break
            print(f"[{name}] {line.rstrip()}")
        
        process.wait()
        if not shutdown_event.is_set():
            print(f"⚠️  {name} stopped unexpectedly")
        
    except Exception as e:
        print(f"❌ Error running {name}: {e}")

def signal_handler(signum, frame):
    """Handle Ctrl+C gracefully."""
    print("\n🛑 Shutdown requested...")
    shutdown_event.set()
    
    # Terminate all processes
    for name, process in processes:
        if process.poll() is None:  # Process is still running
            print(f"🔄 Stopping {name}...")
            process.terminate()
    
    # Wait for graceful shutdown
    time.sleep(2)
    
    # Force kill if necessary
    for name, process in processes:
        if process.poll() is None:
            print(f"⚠️  Force killing {name}...")
            process.kill()
    
    print("✅ All components stopped")
    sys.exit(0)

def check_environment():
    """Check if all required environment variables are set."""
    required_vars = ["ANTHROPIC_API_KEY"]
    optional_vars = ["SERPER_API_KEY", "OPENWEATHER_API_KEY"]
    
    missing_required = [var for var in required_vars if not os.getenv(var)]
    missing_optional = [var for var in optional_vars if not os.getenv(var)]
    
    if missing_required:
        print("❌ Error: Missing required environment variables:")
        for var in missing_required:
            print(f"   - {var}")
        print("\nPlease create a .env file with your API keys or set them in your environment.")
        return False
    
    if missing_optional:
        print("⚠️  Warning: Missing optional environment variables:")
        for var in missing_optional:
            print(f"   - {var}")
        print("Some features may not work without these keys.\n")
    
    return True

def check_dependencies():
    """Check if all required packages are installed."""
    required_packages = [
        ("streamlit", "streamlit"),
        ("uvicorn", "uvicorn"),
        ("fastapi", "fastapi"),
        ("httpx", "httpx"),
        ("mcp", "mcp")
    ]
    
    missing_packages = []
    
    for package_name, import_name in required_packages:
        try:
            __import__(import_name)
        except ImportError:
            missing_packages.append(package_name)
    
    if missing_packages:
        print("❌ Error: Missing required packages:")
        for package in missing_packages:
            print(f"   - {package}")
        print("\nPlease install missing packages:")
        print(f"pip install {' '.join(missing_packages)}")
        return False
    
    return True

def main():
    """Run all components of the MCP project."""
    # Set up signal handler
    signal.signal(signal.SIGINT, signal_handler)
    
    # Get project paths
    project_root = Path(__file__).parent.parent
    server_path = project_root / "server" / "main.py"
    client_path = project_root / "client" / "api.py"
    frontend_path = project_root / "frontend" / "streamlit_app.py"
    
    print("🌟 Unified MCP Project - Starting All Components")
    print("=" * 60)
    print(f"📁 Project root: {project_root}")
    print()
    
    # Check if all files exist
    files_to_check = [
        ("MCP Server", server_path),
        ("FastAPI Client", client_path),
        ("Streamlit Frontend", frontend_path)
    ]
    
    for name, path in files_to_check:
        if not path.exists():
            print(f"❌ Error: {name} not found at {path}")
            return 1
    
    # Check environment and dependencies
    if not check_environment():
        return 1
    
    if not check_dependencies():
        return 1
    
    print("✅ All checks passed! Starting components...\n")
    
    # Define components to run
    components = [
        {
            "name": "MCP Server",
            "command": [sys.executable, str(server_path)],
            "cwd": project_root
        },
        {
            "name": "FastAPI Backend", 
            "command": [
                sys.executable, "-m", "uvicorn",
                "client.api:app",
                "--host", "127.0.0.1",
                "--port", "8000",
                "--reload"
            ],
            "cwd": project_root
        },
        {
            "name": "Streamlit Frontend",
            "command": [
                sys.executable, "-m", "streamlit", "run",
                str(frontend_path),
                "--server.port", "8501",
                "--server.headless", "true"
            ],
            "cwd": project_root
        }
    ]
    
    # Start all components in separate threads
    threads = []
    
    for component in components:
        thread = threading.Thread(
            target=run_component,
            args=(component["name"], component["command"], component["cwd"])
        )
        thread.daemon = True
        thread.start()
        threads.append(thread)
        time.sleep(2)  # Stagger startup
    
    print("\n🎉 All components started!")
    print("-" * 60)
    print("📝 Access Points:")
    print("   • Streamlit Frontend: http://localhost:8501")
    print("   • FastAPI Backend:    http://localhost:8000")
    print("   • API Documentation:  http://localhost:8000/docs")
    print("-" * 60)
    print("Press Ctrl+C to stop all components")
    print()
    
    # Wait for all threads or shutdown signal
    try:
        while not shutdown_event.is_set():
            time.sleep(1)
            
            # Check if any critical processes have died
            alive_processes = [p for _, p in processes if p.poll() is None]
            if len(alive_processes) < len(processes):
                print("⚠️  One or more components stopped unexpectedly")
                break
                
    except KeyboardInterrupt:
        pass
    
    # Cleanup handled by signal handler
    signal_handler(signal.SIGINT, None)

if __name__ == "__main__":
    sys.exit(main())