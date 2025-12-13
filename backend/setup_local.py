#!/usr/bin/env python3
"""
Local setup script for SMART OFFER FINDER backend.
This script helps set up the environment for local development without Docker.
"""

import os
import subprocess
import sys
from pathlib import Path


def check_python_version():
    """Check if Python version is 3.10+"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print("❌ Python 3.10+ is required")
        print(f"   Current version: {version.major}.{version.minor}.{version.micro}")
        return False
    print(f"✅ Python {version.major}.{version.minor}.{version.micro}")
    return True


def check_ollama():
    """Check if Ollama is installed and running"""
    try:
        result = subprocess.run(
            ["ollama", "list"],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            print("✅ Ollama is installed and running")
            return True
        else:
            print("⚠️  Ollama is installed but may not be running")
            print("   Start it with: ollama serve")
            return False
    except FileNotFoundError:
        print("❌ Ollama is not installed")
        print("   Download from: https://ollama.ai")
        return False
    except subprocess.TimeoutExpired:
        print("⚠️  Ollama check timed out")
        return False


def create_directories():
    """Create necessary data directories"""
    base_dir = Path(__file__).parent
    dirs = [
        base_dir / "data" / "pdf",
        base_dir / "data" / "chunks",
        base_dir / "data" / "chroma",
    ]
    for dir_path in dirs:
        dir_path.mkdir(parents=True, exist_ok=True)
        print(f"✅ Created directory: {dir_path}")


def create_env_file():
    """Create .env file if it doesn't exist"""
    env_path = Path(__file__).parent / ".env"
    if env_path.exists():
        print("✅ .env file already exists")
        return
    
    env_content = """# Ollama Configuration
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=gpt-oss:120b-cloud

# Embedding Configuration
# Choose one: "sentence-transformers" or "ollama"
EMBEDDING_BACKEND=sentence-transformers
SENTENCE_MODEL_NAME=all-MiniLM-L6-v2

# If using Ollama for embeddings, uncomment:
# EMBEDDING_BACKEND=ollama
# OLLAMA_EMBED_MODEL=nomic-embed-text

# ChromaDB Configuration
# For ChromaDB Server (leave empty for embedded mode):
# CHROMA_HOST=localhost
# CHROMA_PORT=8000

# Collection name
CHROMA_COLLECTION=smart_offer_finder

# Server Configuration
PORT=8001
FRONTEND_ORIGIN=http://localhost:5173
"""
    env_path.write_text(env_content)
    print(f"✅ Created .env file at {env_path}")
    print("   Please review and adjust settings as needed")


def install_dependencies():
    """Install Python dependencies"""
    print("\n📦 Installing dependencies...")
    try:
        subprocess.run(
            [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
            check=True
        )
        print("✅ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError:
        print("❌ Failed to install dependencies")
        return False


def main():
    """Main setup function"""
    print("🚀 SMART OFFER FINDER - Local Setup\n")
    
    # Change to backend directory
    backend_dir = Path(__file__).parent
    os.chdir(backend_dir)
    
    # Run checks
    checks_passed = True
    checks_passed &= check_python_version()
    checks_passed &= check_ollama()
    
    # Create directories
    print("\n📁 Creating directories...")
    create_directories()
    
    # Create .env file
    print("\n⚙️  Setting up configuration...")
    create_env_file()
    
    # Install dependencies
    if checks_passed:
        install_dependencies()
    
    print("\n" + "="*50)
    print("Setup complete! Next steps:")
    print("="*50)
    print("\n1. Review and adjust .env file if needed")
    print("2. Ensure Ollama is running: ollama serve")
    print("3. Pull required models:")
    print("   ollama pull gpt-oss:120b-cloud")
    print("   ollama pull nomic-embed-text  # if using Ollama embeddings")
    print("\n4. Start the backend:")
    print("   python app.py")
    print("\n5. Or use uvicorn directly:")
    print("   uvicorn app:app --host 0.0.0.0 --port 8001 --reload")
    print("\n📚 See SETUP_LOCAL.md for detailed instructions")
    print("📝 See GEMINI_PROMPT.md for generating simulation data")


if __name__ == "__main__":
    main()

