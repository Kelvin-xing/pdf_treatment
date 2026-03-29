#!/usr/bin/env python3
"""
内容提取器 (extractor.py)
Phase 2: 使用 Claude API 分析 chunks，提取结构化知识用于反家暴 AI agent 知识库

用法:
  python extractor.py --test             # 每本书取 5 chunks 试跑（不花多少钱）
  python extractor.py --all              # 全量处理 1049 chunks
  python extractor.py --book 创伤与复原  # 只处理指定书
  python extractor.py --all --resume     # 跳过已完成的书

环境变量:
  ANTHROPIC_API_KEY  必须设置
"""

import json
import os
import sys
import time
import random
import argparse
from pathlib import Path
from collections import defaultdict

try:
    import anthropic
except ImportError:
    print("错误：请先安装 anthropic 库: pip install anthropic")
    sys.exit(1)

# ── 路径常量 ──────────────────────────────────────────────────

CHUNKS_DIR = Path(__file__).parent / "chunks"
EXTRACTS_DIR = Path(__file__).parent / "extracts"

# ── 分类 → 目标文件映射 ──────────────────────────────────────

CATEGORIES = {
    # 扩展已有库
    "创伤知情":         "支持性回应与基础认知库/01_创伤知情原则.md",
    "家暴创伤理解":     "支持性回应与基础认知库/02_家暴中的创伤与应对理解.md",
    "支持性回应边界":   "支持性回应与基础认知库/03_支持性回应边界与常见误区.md",
    # 新建对话技术库
    "探索阶段技术":     "对话技术与回应框架库/01_探索阶段回应技术.md",
    "领悟阶段技术":     "对话技术与回应框架库/02_领悟阶段引导技术.md",
    "动机式对话":       "对话技术与回应框架库/03_动机式对话技术.md",
    "情绪调节对话":     "对话技术与回应框架库/04_情绪调节对话引导.md",
    "创伤知情对话":     "对话技术与回应框架库/05_创伤知情对话原则.md",
    # 新建认知教育库
    "创伤反应科普":     "认知教育资源库/01_创伤反应科普.md",
    "暴力循环认知":     "认知教育资源库/02_暴力循环与升级认知.md",
    "CPTSD认知":        "认知教育资源库/03_CPTSD基础认知.md",
    "身体情绪认知":     "认知教育资源库/04_情绪与身体反应认知.md",
    # 新建非语言性库
    "呼吸放松练习":     "非语言性知识参考库/01_呼吸与放松练习引导.md",
    "正念觉察练习":     "非语言性知识参考库/02_正念觉察练习引导.md",
    "情绪调节练习":     "非语言性知识参考库/03_情绪调节练习引导.md",
    "专业转介建议":     "非语言性知识参考库/04_专业转介建议.md",
    # 跳过
    "跳过":             None,
}

VALID_CLASSIFICATIONS = list(CATEGORIES.keys())

# ── System Prompt ────────────────────────────────────────────

SYSTEM_PROMPT = """你是一名专业知识库编辑，正在为反家庭暴力 AI 伴侣 agent（Dify 平台）整理心理学和咨询类书籍中的知识内容。

## 产品背景

这个 AI agent 面向家庭暴力受害者，提供文字对话陪伴和知识查询服务。知识库帮助 agent：
- 用创伤知情方式回应受害者的情感诉求
- 解释创伤反应、暴力循环等认知内容
- 指导如何引导对话（探索阶段技术、动机式访谈技术）
- 引导简单的自助练习（呼吸、正念、情绪调节）

## 知识库分类体系

以下是 **16 个目标分类**，每个分类对应知识库中的一个文件：

### 支持性回应与基础认知库（扩展已有）

- **创伤知情**：创伤知情护理原则、减少二次伤害的方法、如何以不责备方式回应受害者。包含：创伤知情历史、十大原则、安全赋权文化等概念
- **家暴创伤理解**：为什么受害者难以离开、创伤反应在家暴中的表现、PTSD/CPTSD 与家暴的关系、创伤对日常功能的影响
- **支持性回应边界**：助人者（包括 AI）的边界与误区、有效回应的基本原则、共情 vs. 建议的平衡、避免二次伤害的具体做法

### 对话技术与回应框架库（新建）

- **探索阶段技术**：开放式提问、情感反映（反映情绪/感受/内容）、积极倾听、建立关系的技术——这些是"助人技术"探索阶段的具体方法
- **领悟阶段技术**：促进觉察的提问、挑战（合理质疑）、及时化技术、解释技术——来自"助人技术"领悟阶段
- **动机式对话**：矛盾心态探索（两面摘要）、改变话语（change talk）的识别和强化、OARS技术（开放式问题/肯定/反映/摘要）——来自"动机式访谈法"
- **情绪调节对话**：如何通过语言引导情绪调节、痛苦承受技术的语言表达——来自"辩证行为疗法"中可文字化的技术
- **创伤知情对话**：AI 对话中如何体现创伤知情、在聊天中保持安全感和赋权原则的具体方法

### 认知教育资源库（新建）

- **创伤反应科普**：什么是创伤反应（通俗解释）、神经系统的战斗/逃跑/冻结反应、为什么会这样——面向受害者的科普
- **暴力循环认知**：暴力循环模式（紧张积累→爆发→蜜月期→循环）、升级过程、为什么依然发生
- **CPTSD认知**：复杂性创伤（长期/童年创伤）的通俗解释、CPTSD 与 PTSD 的区别、常见症状的自我理解
- **身体情绪认知**：创伤如何储存在身体里（通俗版）、情绪与身体反应的关系、为什么身体有记忆

### 非语言性知识参考库（独立库，新建）

- **呼吸放松练习**：可以通过文字描述逐步引导的呼吸练习和肌肉放松步骤
- **正念觉察练习**：正念觉察练习的文字引导步骤，身体扫描等可文字描述的练习
- **情绪调节练习**：DBT 或其他情绪调节技巧中可以文字步骤化描述的练习（非需要肢体操作的部分）
- **专业转介建议**：何时建议寻求专业身体疗法（如 EMDR、躯体疗法）、专业转介的语言表达建议

## 分类为"跳过"的情况

以下内容分类为"跳过"，**不会进入知识库**：
1. OCR 严重损坏：超过 40% 内容是乱码字符（如大量的英文随机字母、格式符号堆积）
2. 纯参考文献/书目/版权页/目录
3. 纯学术理论讨论，无法简化为受害者可用的通俗知识，且不属于任何对话技术
4. 书籍翻译说明、译者序中和知识库无关的部分
5. 内容已在其他分类中完全涵盖，且重复度极高

## 知识提取原则

1. **只保留对用户有直接帮助的内容**，避免学术堆砌
2. **以用户可能问的问题角度提炼**，例如"我怎么跟她说"而不是"本章讲述了..."
3. **结论和关键方法放在前部**
4. **中文表达**，不保留不必要的英文原文段落
5. **不新增书中没有的事实内容**
6. **key_points 要具体可操作**，不要泛泛说"理解创伤"

## 输出格式

必须只输出有效的 JSON 对象，不要有任何额外文字：

```json
{
  "classification": "分类代码",
  "applicable_questions": ["问题1", "问题2", "问题3"],
  "key_points": ["具体知识点1", "具体知识点2", "具体知识点3"],
  "summary": "2-3句话概括这段内容的核心可用知识",
  "language_type": "语言性",
  "skip_reason": null
}
```

字段说明：
- `classification`：必须从以下选一个：创伤知情、家暴创伤理解、支持性回应边界、探索阶段技术、领悟阶段技术、动机式对话、情绪调节对话、创伤知情对话、创伤反应科普、暴力循环认知、CPTSD认知、身体情绪认知、呼吸放松练习、正念觉察练习、情绪调节练习、专业转介建议、跳过
- `applicable_questions`：2-4 个受害者或助人者可能问的具体问题
- `key_points`：2-5 个可操作的具体知识点（如果分类为"跳过"则为空列表）
- `summary`：简短概括（如果分类为"跳过"则写跳过原因摘要）
- `language_type`：语言性（可通过文字对话传达）/ 非语言性（需要身体操作或专业设备）/ 混合
- `skip_reason`：只在 classification 为"跳过"时填写原因，其他情况为 null"""


# ── API 调用函数 ──────────────────────────────────────────────

def call_claude(client: anthropic.Anthropic, chunk: dict, model: str) -> dict | None:
    """调用 Claude API 分析单个 chunk，返回提取结果或 None（失败时）"""
    
    # 预过滤：低质量 chunk 直接跳过
    quality = chunk.get("quality", 1.0)
    if quality < 0.3:
        return {
            "classification": "跳过",
            "applicable_questions": [],
            "key_points": [],
            "summary": f"OCR 质量过低（中文占比 {quality:.1%}），跳过",
            "language_type": "语言性",
            "skip_reason": f"OCR 质量过低（中文占比 {quality:.1%}）",
            "auto_skipped": True,
        }
    
    user_prompt = f"""来源：{chunk['book']} — {chunk['chapter']}
字数：{chunk['char_count']} 字
OCR质量（中文占比）：{quality:.1%}

---

{chunk['text']}"""

    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = client.messages.create(
                model=model,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_prompt}],
            )
            
            raw = response.content[0].text.strip()
            
            # 清理可能的 markdown 代码块
            if raw.startswith("```"):
                lines = raw.split("\n")
                raw = "\n".join(lines[1:-1]) if lines[-1] == "```" else "\n".join(lines[1:])
            
            result = json.loads(raw)
            
            # 验证必填字段
            if "classification" not in result:
                result["classification"] = "跳过"
            if result["classification"] not in VALID_CLASSIFICATIONS:
                result["classification"] = "跳过"
                result["skip_reason"] = f"无效分类：{result.get('classification', '未知')}"
            
            result["auto_skipped"] = False
            return result
            
        except json.JSONDecodeError as e:
            print(f"    JSON 解析失败 (尝试 {attempt+1}/{max_retries}): {e}")
            print(f"    原始回应: {raw[:200]}")
            if attempt < max_retries - 1:
                time.sleep(2)
        except anthropic.RateLimitError:
            wait = 30 * (attempt + 1)
            print(f"    触发速率限制，等待 {wait} 秒...")
            time.sleep(wait)
        except anthropic.APIError as e:
            print(f"    API 错误 (尝试 {attempt+1}/{max_retries}): {e}")
            if attempt < max_retries - 1:
                time.sleep(5)
    
    return None


# ── 处理单本书 ────────────────────────────────────────────────

def process_book(
    book_name: str,
    client: anthropic.Anthropic,
    model: str,
    sample_n: int | None = None,
    delay: float = 0.5,
) -> list[dict]:
    """
    处理一本书的所有 chunks，返回提取结果列表。
    sample_n: 如果不为 None，随机抽取 sample_n 个 chunks（用于测试）
    """
    input_file = CHUNKS_DIR / f"{book_name}.jsonl"
    if not input_file.exists():
        print(f"  找不到文件: {input_file}")
        return []
    
    with open(input_file, "r", encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f]
    
    if sample_n is not None and sample_n < len(chunks):
        random.seed(42)
        chunks = random.sample(chunks, sample_n)
        print(f"  抽样模式: {sample_n}/{len(chunks)} 个 chunks")
    
    print(f"  处理 {len(chunks)} 个 chunks...")
    
    results = []
    skip_count = 0
    error_count = 0
    
    for i, chunk in enumerate(chunks, 1):
        if i % 20 == 0 or i == 1:
            print(f"  进度: {i}/{len(chunks)}...")
        
        result = call_claude(client, chunk, model)
        
        if result is None:
            error_count += 1
            print(f"  ✗ chunk {chunk.get('chunk_index', i)} 处理失败，跳过")
            continue
        
        if result["classification"] == "跳过":
            skip_count += 1
        
        # 合并元数据
        output = {
            "book": chunk["book"],
            "chapter": chunk["chapter"],
            "chunk_index": chunk["chunk_index"],
            "char_count": chunk["char_count"],
            "quality": chunk.get("quality", 1.0),
            **result,
        }
        results.append(output)
        
        # 速率控制
        if not result.get("auto_skipped"):
            time.sleep(delay)
    
    kept = len(results) - skip_count
    print(f"  完成: {kept} 个有效 / {skip_count} 个跳过 / {error_count} 个失败")
    return results


# ── 统计与报告 ────────────────────────────────────────────────

def print_stats(all_results: list[dict]) -> None:
    """输出分类统计报告"""
    by_category = defaultdict(list)
    for r in all_results:
        by_category[r["classification"]].append(r)
    
    print("\n" + "="*60)
    print("分类统计")
    print("="*60)
    
    total = len(all_results)
    skipped = len(by_category.get("跳过", []))
    
    for cat, items in sorted(by_category.items(), key=lambda x: -len(x[1])):
        target_file = CATEGORIES.get(cat, "未知")
        pct = len(items) / total * 100
        print(f"  {cat:12s} {len(items):4d} ({pct:.1f}%)  →  {target_file or '跳过'}")
    
    print(f"\n  合计: {total} 个  /  有效: {total-skipped}  /  跳过: {skipped}")
    
    # 按来源书统计
    print("\n" + "="*60)
    print("来源书统计")
    print("="*60)
    by_book = defaultdict(list)
    for r in all_results:
        by_book[r["book"]].append(r)
    
    for book, items in sorted(by_book.items()):
        skip_n = sum(1 for i in items if i["classification"] == "跳过")
        print(f"  {book}: {len(items)} chunks，跳过 {skip_n}，提取 {len(items)-skip_n}")


# ── 保存结果 ──────────────────────────────────────────────────

def save_results(book_name: str, results: list[dict], is_test: bool = False) -> Path:
    """保存提取结果到 JSONL 文件"""
    EXTRACTS_DIR.mkdir(exist_ok=True)
    prefix = "test_" if is_test else ""
    output_file = EXTRACTS_DIR / f"{prefix}{book_name}.jsonl"
    
    with open(output_file, "w", encoding="utf-8") as f:
        for r in results:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    
    return output_file


# ── 主函数 ──────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Phase 2: Claude API 内容提取")
    
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--test", action="store_true", help="每本书抽 5 个 chunks 试跑")
    mode.add_argument("--all", action="store_true", help="全量处理所有 chunks")
    mode.add_argument("--book", type=str, help="只处理指定书名")
    
    parser.add_argument("--resume", action="store_true", help="跳过已有输出文件的书")
    parser.add_argument("--model", type=str, default="claude-haiku-4-5-20251001",
                        help="使用的 Claude 模型 (默认: claude-haiku-4-5-20251001)")
    parser.add_argument("--delay", type=float, default=0.3,
                        help="每次 API 调用之间的间隔秒数 (默认: 0.3)")
    parser.add_argument("--sample", type=int, default=5,
                        help="--test 模式每本书抽取的 chunk 数 (默认: 5)")
    
    args = parser.parse_args()
    
    # 检查 API key
    # api_key = os.environ.get("ANTHROPIC_API_KEY")
    api_key ="sk-0KNO14cuX4uZOuY9peSDn4YlFFKJxNHUVzn8Kd9N7C88dhy7"
    if not api_key:
        print("错误：请先设置 ANTHROPIC_API_KEY 环境变量")
        print("  export ANTHROPIC_API_KEY=sk-ant-...")
        sys.exit(1)
    
    client = anthropic.Anthropic(api_key=api_key, base_url="https://sz.uyilink.com")
    
    # 确定要处理的书列表
    available_books = [
        f.stem for f in sorted(CHUNKS_DIR.glob("*.jsonl"))
        if not f.stem.startswith("_")
    ]
    
    if not available_books:
        print(f"错误：在 {CHUNKS_DIR} 中找不到 JSONL 文件")
        sys.exit(1)
    
    if args.book:
        if args.book not in available_books:
            print(f"错误：找不到书 '{args.book}'")
            print(f"可用: {available_books}")
            sys.exit(1)
        books_to_process = [args.book]
    else:
        books_to_process = available_books
    
    is_test = args.test
    sample_n = args.sample if is_test else None
    
    print(f"模型: {args.model}")
    print(f"模式: {'测试(' + str(sample_n) + '个/书)' if is_test else '全量'}")
    print(f"书籍: {books_to_process}")
    print()
    
    all_results = []
    
    for book_name in books_to_process:
        prefix = "test_" if is_test else ""
        output_file = EXTRACTS_DIR / f"{prefix}{book_name}.jsonl"
        
        if args.resume and output_file.exists():
            print(f"⏭  跳过（已有结果）: {book_name}")
            # 加载已有结果到统计
            with open(output_file, "r", encoding="utf-8") as f:
                all_results.extend(json.loads(line) for line in f)
            continue
        
        print(f"\n📖 处理: {book_name}")
        results = process_book(book_name, client, args.model, sample_n, args.delay)
        
        if results:
            saved = save_results(book_name, results, is_test)
            print(f"  ✓ 已保存: {saved}")
            all_results.extend(results)
    
    # 输出总体统计
    if all_results:
        print_stats(all_results)
        
        # 保存汇总统计
        EXTRACTS_DIR.mkdir(exist_ok=True)
        prefix = "test_" if is_test else ""
        summary_file = EXTRACTS_DIR / f"{prefix}_summary.json"
        
        from collections import Counter
        by_cat = Counter(r["classification"] for r in all_results)
        by_book = Counter(r["book"] for r in all_results)
        
        summary = {
            "total_chunks": len(all_results),
            "model": args.model,
            "by_classification": dict(by_cat.most_common()),
            "by_book": dict(by_book.most_common()),
            "kb_target_files": {
                cat: CATEGORIES[cat]
                for cat in by_cat
                if cat != "跳过" and cat in CATEGORIES
            },
        }
        with open(summary_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"\n统计已保存: {summary_file}")
    
    print("\n✅ Phase 2 完成")


if __name__ == "__main__":
    main()
