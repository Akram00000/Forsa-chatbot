"""
Quick fix script to remove emojis from logging statements
Run this in the backend directory: python fix_emojis.py
"""
import re
from pathlib import Path

def remove_emojis_from_file(file_path):
    """Remove emoji characters from a Python file"""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace emojis with text equivalents
    replacements = {
        '✅': '[OK]',
        '📄': '[PDF]',
        '📋': '[INFO]',
        '🔍': '[SEARCH]',
        '💾': '[SAVE]',
        '⚠️': '[WARNING]',
        '❌': '[ERROR]'
    }
    
    for emoji, text in replacements.items():
        content = content.replace(emoji, text)
    
    # Write back
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"Fixed: {file_path}")

# Fix main files
backend_dir = Path('.')
files_to_fix = [
    backend_dir / 'app.py',
    backend_dir / 'services' / 'pdf_loader.py',
    backend_dir / 'services' / 'embedding.py',
]

for file_path in files_to_fix:
    if file_path.exists():
        remove_emojis_from_file(file_path)
    else:
        print(f"Not found: {file_path}")

print("\nDone! Now restart your server with: python app.py")