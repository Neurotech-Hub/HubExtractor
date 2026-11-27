#!/usr/bin/env python3
import subprocess
import sys
from pathlib import Path
from datetime import datetime

def get_venv_python():
    """Get the Python executable path from the virtual environment"""
    venv_path = Path(".venv")
    if venv_path.exists():
        if sys.platform == "win32":
            python_exe = venv_path / "Scripts" / "python.exe"
        else:
            python_exe = venv_path / "bin" / "python"
        
        if python_exe.exists():
            return str(python_exe)
    
    # Fallback to system Python if venv not found
    return sys.executable

def run_script(script_name: str, description: str):
    """Run a Python script and handle errors"""
    print(f"\n{'='*60}")
    print(f"Running: {script_name}")
    print(f"Description: {description}")
    print(f"{'='*60}")
    
    # Use the current Python interpreter (should be from virtual environment if activated)
    python_exe = sys.executable
    print(f"Using Python: {python_exe}")
    
    try:
        result = subprocess.run([python_exe, script_name], 
                              capture_output=True, text=True, check=True)
        print(result.stdout)
        if result.stderr:
            print("STDERR:", result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error running {script_name}:")
        print("STDOUT:", e.stdout)
        print("STDERR:", e.stderr)
        return False

def main():
    print("Neurotech Hub Content Extraction Pipeline")
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Define the extraction scripts and their descriptions
    scripts = [
        ("extract_newsletters.py", "Extract newsletter content from Mailchimp archive"),
        ("extract_pages.py", "Extract static website pages"),
        ("extract_posts.py", "Extract blog posts from RSS feeds")
    ]
    
    # Run each script
    success_count = 0
    for script_name, description in scripts:
        if Path(script_name).exists():
            if run_script(script_name, description):
                success_count += 1
        else:
            print(f"\nWarning: {script_name} not found, skipping...")
    
    # Create content index
    print(f"\n{'='*60}")
    print("Creating content index...")
    print(f"{'='*60}")
    
    post_scripts = [
        ("create_content_index.py", "Generate master content index"),
        ("build_site.py", "Rebuild static API + GitHub Pages UI from out/"),
    ]
    for script_name, description in post_scripts:
        if Path(script_name).exists():
            if run_script(script_name, description):
                success_count += 1
        else:
            print(f"\nWarning: {script_name} not found, skipping...")

    expected = len(scripts) + len(post_scripts)

    # Summary
    print(f"\n{'='*60}")
    print("EXTRACTION COMPLETE")
    print(f"{'='*60}")
    print(f"Successful steps: {success_count}/{expected}")
    print(f"Finished at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    if success_count == expected:
        print("\n✅ All extractions completed successfully!")
        print("Content available in:")
        print("  - out/newsletter/ (Newsletter content)")
        print("  - out/website/ (Static pages)")
        print("  - out/blog/ (Blog posts)")
        print("  - out/content_index.json (Master index)")
        print("  - docs/ (API + Pages UI)")
    else:
        print(f"\n⚠️  {expected - success_count} step(s) failed")
        print("Check the output above for details")

if __name__ == "__main__":
    main() 