#!/usr/bin/env python3
"""
知识库组装器 (assembler.py)
Phase 3: 读取 extracts/ 中 Claude API 提取的结构化结果，
按分类聚合，去重，并按 kb_final_v2 编排格式生成 Markdown 文件。

用法:
  python assembler.py              # 处理 extracts/ 下所有 JSONL（非 test_ 前缀）
  python assembler.py --test       # 处理 extracts/ 下 test_ 前缀的文件
  python assembler.py --dry-run    # 只统计，不写文件

产出: kb_final_v3/ 目录（完整保留 kb_final_v2 + 新增内容）
"""

import json
import os
import shutil
import argparse
from pathlib import Path
from collections import defaultdict


# ── 路径常量 ──────────────────────────────────────────────────

BASE_DIR   = Path(__file__).parent
EXTRACTS_DIR = BASE_DIR / "extracts"
KB_V2_DIR  = BASE_DIR / "kb_final_v2"
KB_V3_DIR  = BASE_DIR / "kb_final_v3"

# ── 分类 → 输出文件映射 ──────────────────────────────────────

# 键: extractor.py 中的分类名称
# 值: (子库文件夹, 文件名, 文件标题)
CATEGORY_TARGETS: dict[str, tuple[str, str, str]] = {
    # 扩展已有库
    "创伤知情":       ("支持性回应与基础认知库", "01_创伤知情原则.md",           "创伤知情原则"),
    "家暴创伤理解":   ("支持性回应与基础认知库", "02_家暴中的创伤与应对理解.md", "家暴中的创伤与应对理解"),
    "支持性回应边界": ("支持性回应与基础认知库", "03_支持性回应边界与常见误区.md","支持性回应边界与常见误区"),
    # 对话技术库（新建）
    "探索阶段技术":   ("对话技术与回应框架库", "01_探索阶段回应技术.md",    "探索阶段回应技术"),
    "领悟阶段技术":   ("对话技术与回应框架库", "02_领悟阶段引导技术.md",    "领悟阶段引导技术"),
    "动机式对话":     ("对话技术与回应框架库", "03_动机式对话技术.md",      "动机式对话技术"),
    "情绪调节对话":   ("对话技术与回应框架库", "04_情绪调节对话引导.md",    "情绪调节对话引导"),
    "创伤知情对话":   ("对话技术与回应框架库", "05_创伤知情对话原则.md",    "创伤知情对话原则"),
    # 认知教育库（新建）
    "创伤反应科普":   ("认知教育资源库", "01_创伤反应科普.md",          "创伤反应科普"),
    "暴力循环认知":   ("认知教育资源库", "02_暴力循环与升级认知.md",    "暴力循环与升级认知"),
    "CPTSD认知":      ("认知教育资源库", "03_CPTSD基础认知.md",         "CPTSD基础认知"),
    "身体情绪认知":   ("认知教育资源库", "04_情绪与身体反应认知.md",    "情绪与身体反应认知"),
    # 非语言性库（新建，独立库）
    "呼吸放松练习":   ("非语言性知识参考库", "01_呼吸与放松练习引导.md", "呼吸与放松练习引导"),
    "正念觉察练习":   ("非语言性知识参考库", "02_正念觉察练习引导.md",   "正念觉察练习引导"),
    "情绪调节练习":   ("非语言性知识参考库", "03_情绪调节练习引导.md",   "情绪调节练习引导"),
    "专业转介建议":   ("非语言性知识参考库", "04_专业转介建议.md",       "专业转介建议"),
}

# 哪些分类对应已有 kb_final_v2 文件（需追加而非全新建）
EXISTING_KB_FILES = {
    "创伤知情":       KB_V2_DIR / "支持性回应与基础认知库" / "01_创伤知情原则.md",
    "家暴创伤理解":   KB_V2_DIR / "支持性回应与基础认知库" / "02_家暴中的创伤与应对理解.md",
    "支持性回应边界": KB_V2_DIR / "支持性回应与基础认知库" / "03_支持性回应边界与常见误区.md",
}


# ── 读取提取结果 ──────────────────────────────────────────────

def load_extracts(test_mode: bool) -> list[dict]:
    """读取 extracts/ 下所有 JSONL，返回有效条目列表（跳过 classification=跳过）"""
    prefix = "test_" if test_mode else ""
    pattern = f"{prefix}*.jsonl"
    
    all_records = []
    files = sorted(EXTRACTS_DIR.glob(pattern))
    # 排除 _summary.json 等非书籍文件
    files = [f for f in files if not f.stem.startswith("_")]
    
    if not files:
        print(f"⚠  在 {EXTRACTS_DIR} 中未找到匹配 '{pattern}' 的文件")
        return []
    
    for fpath in files:
        book_name = fpath.stem.removeprefix("test_")
        count = 0
        with open(fpath, "r", encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                if rec.get("classification") not in (None, "跳过"):
                    all_records.append(rec)
                    count += 1
        print(f"  ✓ {book_name}: 加载 {count} 个有效 chunk")
    
    print(f"\n  合计: {len(all_records)} 个有效 chunk")
    return all_records


# ── 去重逻辑 ──────────────────────────────────────────────────

def deduplicate(records: list[dict]) -> list[dict]:
    """
    简单去重策略：
    - 同一分类内，如果两条 key_points 的重叠度 > 60%，保留 char_count 更大的一条
    - 使用基于词集合的 Jaccard 相似度
    """
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        by_cat[r["classification"]].append(r)
    
    deduped_all = []
    total_removed = 0
    
    for cat, items in by_cat.items():
        # 按 char_count 降序排列（保留更大块）
        items_sorted = sorted(items, key=lambda x: x.get("char_count", 0), reverse=True)
        kept = []
        
        for candidate in items_sorted:
            cand_points = set(" ".join(candidate.get("key_points", [])).split())
            
            is_dup = False
            for existing in kept:
                exist_points = set(" ".join(existing.get("key_points", [])).split())
                if not cand_points or not exist_points:
                    continue
                union = cand_points | exist_points
                intersection = cand_points & exist_points
                jaccard = len(intersection) / len(union) if union else 0
                if jaccard > 0.6:
                    is_dup = True
                    break
            
            if not is_dup:
                kept.append(candidate)
            else:
                total_removed += 1
        
        deduped_all.extend(kept)
    
    if total_removed:
        print(f"  去重: 移除 {total_removed} 个高度重复 chunk，保留 {len(deduped_all)} 个")
    
    return deduped_all


# ── 生成 Markdown 文件 ────────────────────────────────────────

def collect_applicable_questions(items: list[dict]) -> list[str]:
    """收集所有 applicable_questions，去重保留前 8 个最不重复的"""
    seen = []
    for item in items:
        for q in item.get("applicable_questions", []):
            q = q.strip()
            if q and q not in seen:
                seen.append(q)
    return seen[:8]


def collect_key_points(items: list[dict]) -> list[tuple[str, str, str]]:
    """
    收集所有 key_points，返回列表：
    (key_point_text, source_book, source_chapter)
    """
    results = []
    for item in items:
        book = item.get("book", "")
        chapter = item.get("chapter", "")
        for kp in item.get("key_points", []):
            kp = kp.strip()
            if kp:
                results.append((kp, book, chapter))
    return results


def build_markdown(
    title: str,
    applicable_questions: list[str],
    key_points_with_source: list[tuple[str, str, str]],
    items: list[dict],
    is_extension: bool = False,
    existing_content: str = "",
) -> str:
    """
    按 kb_final_v2 格式生成 Markdown：
    
    # 标题
    ## 适用问题
    ## 核心内容（按来源书分节）
    """
    lines = []
    
    if is_extension and existing_content:
        # 在已有内容末尾追加"补充内容"章节
        lines.append(existing_content.rstrip())
        lines.append("")
        lines.append("---")
        lines.append("")
        lines.append("## 补充内容（来自书籍知识提取）")
        lines.append("")
    else:
        lines.append(f"# {title}")
        lines.append("")
        
        if applicable_questions:
            lines.append("## 适用问题")
            lines.append("")
            lines.append("本文件适合回答这些问题：")
            lines.append("")
            for q in applicable_questions:
                lines.append(f"- {q}")
            lines.append("")
    
    # 按来源书分组
    by_book: dict[str, list[dict]] = defaultdict(list)
    for item in items:
        by_book[item.get("book", "未知来源")].append(item)
    
    for book_name, book_items in sorted(by_book.items()):
        lines.append(f"## {book_name}")
        lines.append("")
        
        for item in book_items:
            chapter = item.get("chapter", "")
            summary = item.get("summary", "")
            kps = item.get("key_points", [])
            
            if chapter:
                lines.append(f"### {chapter}")
                lines.append("")
            
            if summary:
                lines.append(summary)
                lines.append("")
            
            if kps:
                for kp in kps:
                    kp = kp.strip()
                    if kp:
                        lines.append(f"- {kp}")
                lines.append("")
    
    return "\n".join(lines)


# ── 复制 kb_final_v2 到 kb_final_v3 ──────────────────────────

def copy_v2_to_v3(dry_run: bool) -> None:
    """将 kb_final_v2 完整复制到 kb_final_v3（全新覆盖）"""
    if KB_V3_DIR.exists():
        if not dry_run:
            shutil.rmtree(KB_V3_DIR)
        print(f"  {'[dry-run] ' if dry_run else ''}已清空 {KB_V3_DIR.name}/")
    
    if not dry_run:
        shutil.copytree(KB_V2_DIR, KB_V3_DIR)
    print(f"  {'[dry-run] ' if dry_run else ''}已复制 kb_final_v2 → kb_final_v3")


# ── 主函数 ──────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Phase 3: 知识库组装")
    parser.add_argument("--test", action="store_true",
                        help="使用 extracts/test_*.jsonl（测试模式）")
    parser.add_argument("--dry-run", action="store_true",
                        help="只统计，不写文件")
    args = parser.parse_args()
    
    print("=" * 60)
    print("Phase 3: 知识库组装")
    print("=" * 60)
    
    # 1. 加载提取结果
    print("\n📂 加载提取结果...")
    if not EXTRACTS_DIR.exists():
        print(f"错误：extracts/ 目录不存在，请先运行 Phase 2 (extractor.py)")
        return
    
    records = load_extracts(args.test)
    if not records:
        print("错误：没有可用的提取结果")
        return
    
    # 2. 去重
    print("\n🔍 去重处理...")
    records = deduplicate(records)
    
    # 3. 复制 kb_final_v2
    print("\n📋 准备 kb_final_v3...")
    copy_v2_to_v3(args.dry_run)
    
    # 4. 按分类聚合并生成文件
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        cat = r["classification"]
        by_cat[cat].append(r)
    
    print(f"\n📝 生成知识库文件...")
    
    stats = []
    
    for cat, items in sorted(by_cat.items()):
        if cat not in CATEGORY_TARGETS:
            print(f"  ⚠  未知分类 '{cat}'，跳过")
            continue
        
        subfolder, filename, title = CATEGORY_TARGETS[cat]
        output_path = KB_V3_DIR / subfolder / filename
        
        qs = collect_applicable_questions(items)
        kps = collect_key_points(items)
        
        is_extension = cat in EXISTING_KB_FILES
        existing_content = ""
        if is_extension:
            src = KB_V3_DIR / subfolder / filename
            if src.exists():
                existing_content = src.read_text(encoding="utf-8")
        
        md = build_markdown(title, qs, kps, items, is_extension, existing_content)
        
        if not args.dry_run:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(md, encoding="utf-8")
        
        stats.append({
            "category": cat,
            "file": f"{subfolder}/{filename}",
            "chunks": len(items),
            "key_points": len(kps),
            "applicable_questions": len(qs),
            "is_extension": is_extension,
        })
        
        action = "追加" if is_extension else "新建"
        flag = "[dry-run] " if args.dry_run else ""
        print(f"  {flag}✓ {action}: {subfolder}/{filename}  ({len(items)} chunks, {len(kps)} key_points)")
    
    # 5. 更新 00_分库说明.md
    update_library_index(stats, args.dry_run)
    
    # 6. 打印总结
    print("\n" + "=" * 60)
    print("汇总")
    print("=" * 60)
    new_libs = sorted(set(s["file"].split("/")[0] for s in stats if not s["is_extension"]))
    ext_files = [s["file"] for s in stats if s["is_extension"]]
    
    print(f"  新建子库: {len(new_libs)} 个")
    for lib in new_libs:
        lib_stats = [s for s in stats if s["file"].startswith(lib)]
        total_kps = sum(s["key_points"] for s in lib_stats)
        print(f"    - {lib}  ({len(lib_stats)} 个文件, {total_kps} 个知识点)")
    
    print(f"  扩展已有文件: {len(ext_files)} 个")
    for f in ext_files:
        print(f"    - {f}")
    
    total_kps = sum(s["key_points"] for s in stats)
    print(f"\n  合计 {len(stats)} 个知识库文件，{total_kps} 个知识点")
    print(f"\n  {'[dry-run 模式，未写入文件]' if args.dry_run else f'✅ 输出目录: {KB_V3_DIR}'}")


def update_library_index(stats: list[dict], dry_run: bool) -> None:
    """更新 kb_final_v3/00_分库说明.md，追加新库说明"""
    index_path = KB_V3_DIR / "00_分库说明.md"
    existing = index_path.read_text(encoding="utf-8") if index_path.exists() else ""
    
    # 找出新建的子库
    new_libs: dict[str, list[dict]] = defaultdict(list)
    for s in stats:
        lib = s["file"].split("/")[0]
        if not s["is_extension"]:
            new_libs[lib].append(s)
    
    if not new_libs:
        return
    
    addition_lines = [
        "",
        "---",
        "",
        "## 新增分库（kb_final_v3）",
        "",
    ]
    
    lib_descriptions = {
        "对话技术与回应框架库": (
            "适合承接这些问题：\n\n"
            "- AI 应该怎样引导对话\n"
            "- 怎样开放式提问和情感反映\n"
            "- 如何处理受害者的矛盾心态\n"
            "- 怎样引导情绪调节"
        ),
        "认知教育资源库": (
            "适合承接这些问题：\n\n"
            "- 什么是创伤反应，为什么会这样\n"
            "- 暴力为什么会一再发生\n"
            "- 什么是复杂性创伤（CPTSD）\n"
            "- 身体为什么会有创伤记忆"
        ),
        "非语言性知识参考库": (
            "适合承接这些问题：\n\n"
            "- 有什么简单的呼吸/放松练习\n"
            "- 怎样引导正念觉察\n"
            "- 情绪调节有哪些文字可引导的步骤\n"
            "- 什么时候应该建议寻求专业帮助"
        ),
    }
    
    for lib_name, lib_stats in sorted(new_libs.items()):
        addition_lines.append(f"### {lib_name}")
        addition_lines.append("")
        if lib_name in lib_descriptions:
            addition_lines.append(lib_descriptions[lib_name])
            addition_lines.append("")
        addition_lines.append("对应文件：")
        addition_lines.append("")
        for s in sorted(lib_stats, key=lambda x: x["file"]):
            fname = s["file"].split("/", 1)[-1]
            addition_lines.append(f"- `{s['file']}`")
        addition_lines.append("")
    
    new_content = existing.rstrip() + "\n" + "\n".join(addition_lines)
    
    if not dry_run:
        index_path.write_text(new_content, encoding="utf-8")
        print(f"  ✓ 已更新: kb_final_v3/00_分库说明.md")


if __name__ == "__main__":
    main()
