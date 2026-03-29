#!/usr/bin/env python3
"""
文檔分塊工具 (chunker.py)
將整理資料庫中的書籍 Markdown 按章節/段落自動分塊，輸出 JSONL 格式。

三種分塊策略：
1. class_marker: 使用 {.p1}/{.p2}/{.title4-6} 標記 (创伤与复原, 身体从未忘记, 不原谅也没关系)
2. heading: 使用 # 標題 (有少量 # 標題的文件)
3. paragraph: 按段落分塊 + 大小控制 (OCR 品質差的文件)

用法: python chunker.py [--min-size 800] [--max-size 3000] [--target-size 2000]
"""

import json
import os
import re
import sys
import argparse
from pathlib import Path
from dataclasses import dataclass, asdict


# ── 常量 ──────────────────────────────────────────────

SOURCE_DIR = Path(__file__).parent / "整理資料庫"
OUTPUT_DIR = Path(__file__).parent / "chunks"

# 書名映射（簡化文件名 → 短書名）
BOOK_NAMES = {
    "不原谅也没关系": "不原谅也没关系",
    "创伤与复原": "创伤与复原",
    "动机式访谈法": "动机式访谈法",
    "助人技术": "助人技术",
    "身体从未忘记": "身体从未忘记",
    "辩证行为疗法": "辩证行为疗法",
}


@dataclass
class Chunk:
    book: str
    chapter: str
    chunk_index: int
    char_count: int
    text: str
    quality: float = 1.0  # 中文佔比，0.0~1.0


# ── 工具函數 ──────────────────────────────────────────

def identify_book(filename: str) -> str:
    """從文件名識別書名"""
    for key, name in BOOK_NAMES.items():
        if key in filename:
            return name
    return filename


def clean_metadata(text: str) -> str:
    """清理 HTML/CSS 標記、圖片、錨點等，保留正文"""
    # 移除完整的 SVG/image 區塊
    text = re.sub(r'<svg[^>]*>.*?</svg>', '', text, flags=re.DOTALL)
    text = re.sub(r'<image[^>]*/?>', '', text)
    text = re.sub(r'<div[^>]*>\s*</div>', '', text, flags=re.DOTALL)
    # 移除殘留 HTML 標籤
    text = re.sub(r'</?(?:div|svg|image|span|br|hr|table|tr|td|th|ul|ol|li|a|img|p)\b[^>]*>', '', text)
    # 移除 ::: {.kindle-cn-*} 容器（包含整個區塊）
    text = re.sub(r'^:::\s*\{[^}]*\}\s*$', '', text, flags=re.MULTILINE)
    text = re.sub(r'^:::\s*$', '', text, flags=re.MULTILINE)
    # 移除 {#partXXXX.html#sigil_toc_id_X .titleN} 類標記
    text = re.sub(r'\{#[^}]+\}', '', text)
    # 移除 {.p1}{.p2}{.title4}{.kindle-cn-*} 等 class 標記
    text = re.sub(r'\{\.[\w\-]+\}', '', text)
    # 移除 markdown 圖片引用
    text = re.sub(r'!\[[^\]]*\]\([^)]+\)', '', text)
    # 移除內部 HTML 鏈接 [文字](#partNNNN.html#xxx)
    text = re.sub(r'\[([^\]]*)\]\(#?part\d+\.html[^)]*\)', r'\1', text)
    # 移除腳註引用 [\[1\]](#textNNN.html#ch1)
    text = re.sub(r'\[\\?\[(\d+)\\?\]\]\([^)]+\)', r'[\1]', text)
    # 移除 markdown 腳註引用 
    text = re.sub(r'\^\[\\?\[\d+\\?\]\]\([^)]+\)\{[^}]*\}\^', '', text)
    # 移除空的 markdown 鏈接 []
    text = re.sub(r'\[\s*\]', '', text)
    # 壓縮多餘空行
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def is_noise_line(line: str) -> bool:
    """判斷是否為 OCR 雜訊行"""
    stripped = line.strip()
    if not stripped:
        return False  # 空行不算雜訊，保留用於段落分割
    # 純符號/極短雜訊
    if re.match(r'^[\s\-_=—《》「」\(\)（）\d\.了|人二站，]+$', stripped):
        return True
    # 純分隔線
    if re.match(r'^[=\-]{5,}$', stripped):
        return True
    # 純 markdown/HTML 格式標記行
    if re.match(r'^(::: *$|:::$)', stripped):
        return True
    return False


def is_toc_or_meta(text: str) -> bool:
    """判斷整段文字是否為目錄、出版資訊或參考文獻"""
    # 計算目錄鏈接數量
    toc_links = len(re.findall(r'\[.*?\]\(#?part\d+', text))
    if toc_links > 3:
        return True
    # 出版社/ISBN 資訊
    if re.search(r'ISBN\s*\d', text) and len(text) < 2000:
        return True
    # 純英文參考文獻區塊（超過 70% 英文字母 + 數字）
    alpha_num = len(re.findall(r'[a-zA-Z0-9]', text))
    total = len(text.replace(' ', '').replace('\n', ''))
    if total > 100 and alpha_num / total > 0.7:
        return True
    return False


def chinese_ratio(text: str) -> float:
    """計算中文字符佔有效字符的比例，作為 OCR 品質參考"""
    clean = text.replace(' ', '').replace('\n', '')
    if not clean:
        return 0.0
    chinese_chars = len(re.findall(r'[\u4e00-\u9fff]', clean))
    # 排除純標點
    non_space = len(clean)
    return chinese_chars / non_space if non_space > 0 else 0.0


def extract_chapter_title(line: str) -> str | None:
    """嘗試從行中提取章節標題"""
    # {.p1} 部分級標題
    m = re.match(r'^(.+?)\s*\{\.p1\}', line)
    if m:
        return m.group(1).strip()
    # {.p2} 章節級標題
    m = re.match(r'^(.+?)\s*\{(?:#[^}]*)?\s*\.p2\}', line)
    if m:
        return m.group(1).strip()
    # ### 標題 with {.title4}
    m = re.match(r'^#{1,6}\s*(.+?)\s*\{[^}]*\.title\d[^}]*\}', line)
    if m:
        return m.group(1).strip()
    # 普通 # 標題
    m = re.match(r'^(#{1,3})\s+(.+)', line)
    if m:
        return m.group(2).strip()
    return None


# ── 分塊策略 ──────────────────────────────────────────

def detect_strategy(text: str) -> str:
    """自動偵測文件適用的分塊策略"""
    p_markers = len(re.findall(r'\{\.p[12]\}', text))
    title_markers = len(re.findall(r'\{\.title\d\}', text))
    heading_lines = len(re.findall(r'^#{1,3}\s+', text, re.MULTILINE))
    
    if p_markers >= 5 or title_markers >= 5:
        return "class_marker"
    if heading_lines >= 5:
        return "heading"
    return "paragraph"


def split_by_class_markers(text: str) -> list[tuple[str, str]]:
    """用 {.p1}/{.p2}/{.titleN} 標記分塊，返回 [(title, content), ...]"""
    # 匹配包含 class 標記的行
    pattern = re.compile(
        r'^(.+?\{\.(?:p[12]|title\d)[^}]*\}.*?)$',
        re.MULTILINE
    )
    
    sections = []
    last_end = 0
    last_title = "前言/封面"
    
    for m in pattern.finditer(text):
        # 截取上一段
        content = text[last_end:m.start()].strip()
        if content:
            sections.append((last_title, content))
        
        # 提取新標題
        title = extract_chapter_title(m.group(1))
        last_title = title or m.group(1).strip()[:50]
        last_end = m.end()
    
    # 最後一段
    content = text[last_end:].strip()
    if content:
        sections.append((last_title, content))
    
    return sections


def split_by_headings(text: str) -> list[tuple[str, str]]:
    """用 # 標題分塊"""
    pattern = re.compile(r'^(#{1,3})\s+(.+)$', re.MULTILINE)
    
    sections = []
    last_end = 0
    last_title = "開頭"
    
    for m in pattern.finditer(text):
        content = text[last_end:m.start()].strip()
        if content:
            sections.append((last_title, content))
        last_title = m.group(2).strip()[:80]
        last_end = m.end()
    
    content = text[last_end:].strip()
    if content:
        sections.append((last_title, content))
    
    return sections


def split_by_paragraphs(text: str) -> list[tuple[str, str]]:
    """按段落分塊（用於 OCR 品質差的文件）"""
    # 以雙換行分段
    paragraphs = re.split(r'\n\s*\n', text)
    sections = []
    for i, para in enumerate(paragraphs):
        para = para.strip()
        if para and len(para) > 20:  # 過濾極短雜訊段
            # 嘗試用前 30 字作為標題
            title_text = para[:50].replace('\n', ' ')
            sections.append((f"段落_{i+1}: {title_text}", para))
    return sections


# ── 大小控制 ──────────────────────────────────────────

def enforce_size_limits(
    sections: list[tuple[str, str]], 
    min_size: int, 
    max_size: int,
    target_size: int
) -> list[tuple[str, str]]:
    """
    對分塊結果進行大小控制：
    - 超過 max_size 的塊：按段落再切分；若單段超大則按句子切
    - 小於 min_size 的塊：與相鄰塊合併
    """
    result = []
    
    # 第一步：拆分過大的塊
    for title, content in sections:
        if len(content) <= max_size:
            result.append((title, content))
        else:
            # 按雙換行拆分
            paragraphs = re.split(r'\n\s*\n', content)
            current_chunk = ""
            sub_index = 0
            
            for para in paragraphs:
                # 如果單段就超大，按句子切
                if len(para) > max_size:
                    # 先保存已積累的
                    if current_chunk.strip():
                        result.append((f"{title} (續{sub_index+1})", current_chunk.strip()))
                        sub_index += 1
                        current_chunk = ""
                    # 按中/英文句號切
                    sentences = re.split(r'(?<=[。！？.!?])\s*', para)
                    sent_chunk = ""
                    for sent in sentences:
                        if sent_chunk and len(sent_chunk) + len(sent) > target_size:
                            result.append((f"{title} (續{sub_index+1})", sent_chunk.strip()))
                            sub_index += 1
                            sent_chunk = sent
                        else:
                            sent_chunk = sent_chunk + sent if sent_chunk else sent
                    if sent_chunk.strip():
                        current_chunk = sent_chunk
                elif current_chunk and len(current_chunk) + len(para) > target_size:
                    result.append((f"{title} (續{sub_index+1})", current_chunk.strip()))
                    current_chunk = para
                    sub_index += 1
                else:
                    current_chunk = current_chunk + "\n\n" + para if current_chunk else para
            
            if current_chunk.strip():
                if sub_index > 0:
                    result.append((f"{title} (續{sub_index+1})", current_chunk.strip()))
                else:
                    result.append((title, current_chunk.strip()))
    
    # 第二步：合併過小的塊（前向合併）
    merged = []
    i = 0
    while i < len(result):
        title, content = result[i]
        
        # 如果當前塊太小，嘗試向後合併
        while len(content) < min_size and i + 1 < len(result):
            i += 1
            next_title, next_content = result[i]
            content = content + "\n\n" + next_content
            title = title  # 保留第一個標題
        
        merged.append((title, content))
        i += 1
    
    # 第三步：檢查最後一塊是否太小，如果是則向前合併
    if len(merged) >= 2 and len(merged[-1][1]) < min_size:
        last_title, last_content = merged.pop()
        prev_title, prev_content = merged.pop()
        merged.append((prev_title, prev_content + "\n\n" + last_content))
    
    return merged


# ── 主流程 ──────────────────────────────────────────

def process_book(filepath: Path, min_size: int, max_size: int, target_size: int) -> list[Chunk]:
    """處理單本書，返回 Chunk 列表"""
    book_name = identify_book(filepath.name)
    
    with open(filepath, 'r', encoding='utf-8') as f:
        raw_text = f.read()
    
    # 偵測策略
    strategy = detect_strategy(raw_text)
    print(f"  策略: {strategy}")
    
    # 分塊
    if strategy == "class_marker":
        sections = split_by_class_markers(raw_text)
    elif strategy == "heading":
        sections = split_by_headings(raw_text)
    else:
        sections = split_by_paragraphs(raw_text)
    
    print(f"  初始分段: {len(sections)}")
    
    # 清理元數據
    sections = [(title, clean_metadata(content)) for title, content in sections]
    
    # 過濾 TOC/出版資訊/純英文參考文獻
    filtered_sections = []
    toc_count = 0
    for title, content in sections:
        if is_toc_or_meta(content):
            toc_count += 1
            continue
        filtered_sections.append((title, content))
    if toc_count:
        print(f"  過濾 TOC/meta/refs: {toc_count} 段")
    sections = filtered_sections
    
    # 過濾空段
    sections = [(t, c) for t, c in sections if c and len(c.strip()) > 50]
    
    # 大小控制
    sections = enforce_size_limits(sections, min_size, max_size, target_size)
    
    print(f"  大小控制後: {len(sections)}")
    
    # 生成 Chunk 對象
    chunks = []
    for idx, (title, content) in enumerate(sections):
        # 過濾雜訊行
        lines = content.split('\n')
        clean_lines = [l for l in lines if not is_noise_line(l)]
        clean_content = '\n'.join(clean_lines).strip()
        
        if len(clean_content) < 50:
            continue
        
        # 計算中文比例作為品質分數
        quality = round(chinese_ratio(clean_content), 2)
        
        chunks.append(Chunk(
            book=book_name,
            chapter=title.strip(),
            chunk_index=idx,
            char_count=len(clean_content),
            text=clean_content,
            quality=quality,
        ))
    
    return chunks


def main():
    parser = argparse.ArgumentParser(description="文檔分塊工具")
    parser.add_argument("--min-size", type=int, default=800, help="最小塊大小（字元）")
    parser.add_argument("--max-size", type=int, default=3000, help="最大塊大小（字元）")
    parser.add_argument("--target-size", type=int, default=2000, help="目標塊大小（字元）")
    args = parser.parse_args()
    
    OUTPUT_DIR.mkdir(exist_ok=True)
    
    # 找到所有源文件
    source_files = sorted(SOURCE_DIR.glob("*.md"))
    if not source_files:
        print(f"錯誤：在 {SOURCE_DIR} 中找不到 .md 文件")
        sys.exit(1)
    
    print(f"找到 {len(source_files)} 個源文件\n")
    
    total_chunks = 0
    summary = []
    
    for filepath in source_files:
        book_name = identify_book(filepath.name)
        print(f"處理: {book_name}")
        
        chunks = process_book(filepath, args.min_size, args.max_size, args.target_size)
        
        # 輸出 JSONL
        output_file = OUTPUT_DIR / f"{book_name}.jsonl"
        with open(output_file, 'w', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(asdict(chunk), ensure_ascii=False) + '\n')
        
        # 統計
        sizes = [c.char_count for c in chunks]
        qualities = [c.quality for c in chunks]
        avg_size = sum(sizes) / len(sizes) if sizes else 0
        min_s = min(sizes) if sizes else 0
        max_s = max(sizes) if sizes else 0
        avg_q = sum(qualities) / len(qualities) if qualities else 0
        low_q = sum(1 for q in qualities if q < 0.3)
        
        stats = {
            "book": book_name,
            "chunks": len(chunks),
            "avg_chars": round(avg_size),
            "min_chars": min_s,
            "max_chars": max_s,
            "total_chars": sum(sizes),
            "avg_quality": round(avg_q, 2),
            "low_quality_chunks": low_q,
        }
        summary.append(stats)
        total_chunks += len(chunks)
        
        print(f"  輸出: {len(chunks)} 個 chunks")
        print(f"  大小: 平均 {avg_size:.0f} / 最小 {min_s} / 最大 {max_s} 字元")
        print(f"  品質: 平均中文佔比 {avg_q:.1%} / 低品質(<30%) {low_q} 個")
        print()
    
    # 輸出總結
    print("=" * 60)
    print(f"總計: {total_chunks} 個 chunks")
    print()
    
    # 保存統計
    stats_file = OUTPUT_DIR / "_stats.json"
    with open(stats_file, 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"統計已保存至: {stats_file}")


if __name__ == "__main__":
    main()
