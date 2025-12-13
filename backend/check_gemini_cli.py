
import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    with open("gemini_debug.txt", "w") as f:
        f.write("ERROR: No GEMINI_API_KEY found in .env\n")
    exit(1)

genai.configure(api_key=api_key)

try:
    with open("gemini_debug.txt", "w") as f:
        f.write(f"Checking key: {api_key[:10]}...\n")
        f.write("Available models:\n")
        found_any = False
        for m in genai.list_models():
            if 'generateContent' in m.supported_generation_methods:
                f.write(f"- {m.name}\n")
                found_any = True
        if not found_any:
            f.write("No models found with generateContent support.\n")
            
except Exception as e:
    with open("gemini_debug.txt", "w") as f:
        f.write(f"EXCEPTION: {str(e)}\n")
