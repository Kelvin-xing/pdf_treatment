#!/usr/bin/env python3
"""
merge_prompt_to_kb.py

For each subfolder under kb_final_v2/:
  1. Read 00_prompt.md and all other *.md KB files.
  2. Ask Claude to:
       a. Identify factual / reference information in the prompt that properly
          belongs in one of the KB files, and produce updated KB file content.
       b. Rewrite 00_prompt.md so it contains ONLY response/behaviour principles.
  3. Write the updated files back to disk (original files are backed up with .bak).

Usage:
    python merge_prompt_to_kb.py [--dry-run]

Environment:
    ANTHROPIC_API_KEY  – required (or set in the script below)
"""

import os
import sys
import json
import shutil
import argparse
from pathlib import Path

import anthropic

# ── Configuration ──────────────────────────────────────────────────────────────

KB_ROOT = Path(__file__).parent / "kb_final_v2"

SUBFOLDERS = [
    "安全与行动资源库",
    "支持性回应与基础认知库",
    "法律与文书库",
]

MODEL = "claude-opus-4-5"
MAX_TOKENS = 8192

# ── Helpers ────────────────────────────────────────────────────────────────────

def read_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_file(path: Path, content: str, backup: bool = True):
    if backup and path.exists():
        shutil.copy2(path, path.with_suffix(path.suffix + ".bak"))
    path.write_text(content, encoding="utf-8")
    print(f"  ✓ Written: {path.relative_to(KB_ROOT.parent)}")


def build_system_prompt() -> str:
    return """\
你是一名知识库架构专家，专门整理反家暴AI助手的知识库与系统提示词。

你的任务是：
1. 分析一个知识库文件夹，其中包含：
   - 00_prompt.md：AI模块的系统提示词（包含角色定义、执行流程、操作指引等）
   - 其他 *.md 文件：知识库文档，储存给AI检索的参考资料

2. 识别 00_prompt.md 中哪些内容属于"可检索的参考信息"——
   即那些用户可以直接从知识库中查阅的事实性内容，例如：
   - 具体操作步骤与流程
   - 法律条款与规定
   - 资源联系方式与机构信息
   - 误区澄清与说明性内容
   - 示范话术（如果可作为独立参考）
   这些内容应当归并进对应的知识库文件中（选择最相关的那个，或建议新增文件）。

3. 00_prompt.md 中应当保留的内容只有：
   - 角色定义（一句话即可）
   - 核心回应原则（价值观约束、风格要求等）
   - 工作流程的框架（简要提及阶段与子模块，但不包含具体操作细节）

4. 输出格式必须是合法的 JSON，结构如下：
{
  "updated_prompt": "<00_prompt.md 的新内容（仅保留回应原则）>",
  "updated_kb_files": {
    "<文件名，如 01_报警与警方协助.md>": "<该文件的完整新内容>",
    ...
  },
  "reasoning": "<简短说明你做了哪些归并决策>"
}

规则：
- updated_kb_files 只列出需要修改或新增的文件，不变的文件不要包含在内。
- 归并时保持原有知识库文件的风格和格式，将新内容自然地整合进去，不要重复已有内容。
- 输出必须是可被 json.loads() 解析的纯 JSON，不要包含代码块标记（```json）。
"""


def build_user_message(folder_name: str, prompt_content: str, kb_files: dict[str, str]) -> str:
    kb_section = "\n\n".join(
        f"### 文件：{fname}\n\n{content}"
        for fname, content in kb_files.items()
    )
    return f"""\
## 文件夹：{folder_name}

### 文件：00_prompt.md

{prompt_content}

---

## 现有知识库文件

{kb_section}
"""


# ── Core logic ─────────────────────────────────────────────────────────────────

def process_folder(client: anthropic.Anthropic, folder_path: Path, dry_run: bool):
    folder_name = folder_path.name
    print(f"\n{'='*60}")
    print(f"Processing: {folder_name}")
    print(f"{'='*60}")

    prompt_path = folder_path / "00_prompt.md"
    if not prompt_path.exists():
        print(f"  ⚠ No 00_prompt.md found, skipping.")
        return

    prompt_content = read_file(prompt_path)

    # Collect all other markdown files
    kb_files: dict[str, str] = {}
    for md_path in sorted(folder_path.glob("*.md")):
        if md_path.name == "00_prompt.md":
            continue
        kb_files[md_path.name] = read_file(md_path)

    if not kb_files:
        print(f"  ⚠ No KB files found besides 00_prompt.md, skipping.")
        return

    print(f"  KB files found: {list(kb_files.keys())}")
    print(f"  Calling Claude ({MODEL})...")

    # Call Claude
    message = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=build_system_prompt(),
        messages=[
            {
                "role": "user",
                "content": build_user_message(folder_name, prompt_content, kb_files),
            }
        ],
    )

    raw_response = message.content[0].text.strip()

    # Parse JSON response
    try:
        result = json.loads(raw_response)
    except json.JSONDecodeError as e:
        print(f"  ✗ Failed to parse Claude's response as JSON: {e}")
        print(f"  Raw response (first 500 chars):\n{raw_response[:500]}")
        return

    updated_prompt: str = result.get("updated_prompt", "")
    updated_kb_files: dict[str, str] = result.get("updated_kb_files", {})
    reasoning: str = result.get("reasoning", "")

    print(f"\n  Reasoning: {reasoning}")

    if dry_run:
        print("\n  [DRY RUN] Would write the following files:")
        print(f"    - 00_prompt.md (updated)")
        for fname in updated_kb_files:
            print(f"    - {fname} (updated)")
        print("\n  [DRY RUN] Updated prompt preview (first 300 chars):")
        print(f"    {updated_prompt[:300]}")
    else:
        # Write updated prompt
        if updated_prompt:
            write_file(prompt_path, updated_prompt)
        else:
            print("  ⚠ Claude returned empty updated_prompt, skipping prompt update.")

        # Write updated KB files
        for fname, content in updated_kb_files.items():
            kb_path = folder_path / fname
            write_file(kb_path, content)

    print(f"\n  Done: {folder_name}")


# ── Entry point ────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show what would be changed without writing any files.",
    )
    parser.add_argument(
        "--folder",
        type=str,
        default=None,
        help=f"Process only this subfolder. Options: {SUBFOLDERS}",
    )
    args = parser.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        print("Error: ANTHROPIC_API_KEY environment variable is not set.", file=sys.stderr)
        sys.exit(1)

    client = anthropic.Anthropic(api_key=api_key)

    target_folders = SUBFOLDERS
    if args.folder:
        if args.folder not in SUBFOLDERS:
            print(f"Error: '{args.folder}' is not a recognised subfolder.", file=sys.stderr)
            print(f"Valid options: {SUBFOLDERS}", file=sys.stderr)
            sys.exit(1)
        target_folders = [args.folder]

    if args.dry_run:
        print("*** DRY RUN MODE — no files will be modified ***\n")

    for folder_name in target_folders:
        folder_path = KB_ROOT / folder_name
        if not folder_path.is_dir():
            print(f"⚠ Folder not found: {folder_path}")
            continue
        process_folder(client, folder_path, dry_run=args.dry_run)

    print("\n\nAll done.")


if __name__ == "__main__":
    main()
