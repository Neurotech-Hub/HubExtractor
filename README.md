# Neurotech Hub Content Extraction Pipeline

This project extracts content from newsletters, website pages, and blog posts to create a comprehensive content index.

## Setup

### 1. Virtual Environment Setup

The project uses a Python virtual environment located in `.venv/`. To set it up:

```bash
# Create virtual environment
python3 -m venv .venv

# Activate virtual environment
# On macOS/Linux:
source .venv/bin/activate
# On Windows:
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. VS Code Configuration

To use the VS Code play button with the virtual environment:

1. **Open Command Palette**: `Cmd+Shift+P` (macOS) or `Ctrl+Shift+P` (Windows/Linux)
2. **Select Python Interpreter**: Type "Python: Select Interpreter" and select it
3. **Choose Virtual Environment**: Look for and select the interpreter in `.venv/bin/python` (macOS/Linux) or `.venv\Scripts\python.exe` (Windows)

**Alternative method:**
- Press `Cmd+Shift+P` (macOS) or `Ctrl+Shift+P` (Windows/Linux)
- Type "Python: Select Interpreter"
- Click "Enter interpreter path..."
- Browse to `.venv/bin/python` (macOS/Linux) or `.venv\Scripts\python.exe` (Windows)

### 3. Verify Setup

You should see the selected Python interpreter in the bottom-left corner of VS Code, showing something like:
```
Python 3.x.x 64-bit ('.venv': venv)
```

## Usage

### Run All Extractions
Click the play button on `main.py` or run:
```bash
python main.py
```

### Run Individual Scripts
- `extract_newsletters.py` - Extract newsletter content from Mailchimp
- `extract_pages.py` - Extract static website pages  
- `extract_posts.py` - Extract blog posts from RSS feeds
- `create_content_index.py` - Generate master content index

## Output

All extracted content is saved to the `out/` directory:
- `out/newsletters/` - Newsletter content (HTML, JSON, TXT)
- `out/website/` - Static pages
- `out/blog/` - Blog posts
- `out/content_index.json` - Master index of all content

## Troubleshooting

**VS Code play button not working:**
1. Ensure you've selected the correct Python interpreter (see VS Code Configuration above)
2. Check that the virtual environment is activated
3. Verify all dependencies are installed: `pip install -r requirements.txt`

**Permission errors:**
- On macOS/Linux, you may need to make scripts executable: `chmod +x *.py`

**Virtual environment not found:**
- Ensure the `.venv` directory exists
- Recreate the virtual environment if needed
