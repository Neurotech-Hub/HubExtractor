#!/usr/bin/env python3
import json
import re
from pathlib import Path
from datetime import datetime

def clean_text(text: str) -> str:
    """Basic text cleaning - remove excessive whitespace, normalize line breaks"""
    # Remove excessive whitespace
    text = re.sub(r'\s+', ' ', text)
    # Remove excessive line breaks
    text = re.sub(r'\n\s*\n', '\n\n', text)
    # Strip leading/trailing whitespace
    text = text.strip()
    return text

def load_metadata(meta_path: Path) -> dict:
    """Load metadata from JSON file"""
    try:
        with open(meta_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return {}

def process_category(category_dir: Path) -> dict:
    """Process all content in a category directory"""
    category_name = category_dir.name
    content = []
    
    # Find all txt files in the category
    txt_files = list(category_dir.glob("*.txt"))
    
    for txt_file in txt_files:
        # Get corresponding metadata file
        meta_file = txt_file.with_suffix('.json')
        metadata = load_metadata(meta_file) if meta_file.exists() else {}
        
        # Read and clean the text content
        try:
            with open(txt_file, 'r', encoding='utf-8') as f:
                raw_text = f.read()
            
            cleaned_text = clean_text(raw_text)
            
            # Create content entry
            entry = {
                "id": txt_file.stem,
                "title": metadata.get("title", txt_file.stem),
                "source_url": metadata.get("source_url", ""),
                "final_url": metadata.get("final_url", ""),
                "content": cleaned_text,
                "metadata": metadata
            }
            
            content.append(entry)
            
        except Exception as e:
            print(f"Error processing {txt_file}: {e}")
    
    return {
        "category": category_name,
        "count": len(content),
        "content": content
    }

def main():
    out_dir = Path("out")
    
    if not out_dir.exists():
        print("No 'out' directory found. Run the extraction scripts first.")
        return
    
    # Find all category directories
    categories = [d for d in out_dir.iterdir() if d.is_dir()]
    
    if not categories:
        print("No category directories found in 'out' directory.")
        return
    
    # Process each category
    content_index = {
        "generated_at": datetime.now().isoformat(),
        "total_categories": len(categories),
        "categories": {}
    }
    
    for category_dir in categories:
        print(f"Processing category: {category_dir.name}")
        category_data = process_category(category_dir)
        content_index["categories"][category_dir.name] = category_data
    
    # Save the content index
    output_file = out_dir / "content_index.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(content_index, f, ensure_ascii=False, indent=2)
    
    print(f"\nContent index created: {output_file}")
    print(f"Categories processed: {list(content_index['categories'].keys())}")
    
    # Print summary
    total_items = sum(cat["count"] for cat in content_index["categories"].values())
    print(f"Total content items: {total_items}")

if __name__ == "__main__":
    main() 