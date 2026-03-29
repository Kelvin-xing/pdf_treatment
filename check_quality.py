#!/usr/bin/env python3
"""Phase 1 品質抽檢腳本：隨機抽取 chunk 並顯示內容"""
import json
import os
import random

CHUNKS_DIR = "chunks"
random.seed(42)

def check_book(filename):
    path = os.path.join(CHUNKS_DIR, filename)
    with open(path, "r", encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    
    book = filename.replace(".jsonl", "")
    print(f"\n{'='*60}")
    print(f"📖 {book}  ({len(chunks)} chunks)")
    print(f"{'='*60}")
    
    # Find extreme chunks
    smallest = min(chunks, key=lambda c: len(c["text"]))
    largest = max(chunks, key=lambda c: len(c["text"]))
    
    # Size distribution
    sizes = [len(c["text"]) for c in chunks]
    under500 = sum(1 for s in sizes if s < 500)
    under800 = sum(1 for s in sizes if s < 800)
    over3000 = sum(1 for s in sizes if s > 3000)
    
    print(f"  Size distribution: <500={under500}, <800={under800}, >3000={over3000}")
    
    # Show smallest chunk
    print(f"\n  --- SMALLEST chunk (idx={smallest['chunk_index']}, {len(smallest['text'])} chars) ---")
    print(f"  {smallest['text'][:300]}")
    
    # Show largest chunk  
    if len(largest["text"]) > 3000:
        print(f"\n  --- LARGEST chunk (idx={largest['chunk_index']}, {len(largest['text'])} chars) ---")
        print(f"  {largest['text'][:300]}")
    
    # Random 3 samples
    sample_indices = random.sample(range(len(chunks)), min(3, len(chunks)))
    for idx in sample_indices:
        c = chunks[idx]
        print(f"\n  --- SAMPLE chunk #{idx} (idx={c['chunk_index']}, {len(c['text'])} chars) ---")
        text = c["text"]
        # Show first 400 chars
        preview = text[:400]
        if len(text) > 400:
            preview += "..."
        print(f"  {preview}")

# Check all books
for fname in sorted(os.listdir(CHUNKS_DIR)):
    if fname.endswith(".jsonl"):
        check_book(fname)

print("\n" + "="*60)
print("品質抽檢完成")
