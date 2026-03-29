"""文件掃描模塊：識別知識庫目錄並讀取 markdown 文件"""
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
from config import Config


@dataclass
class KnowledgeFile:
    """單個知識庫文件"""
    path: Path
    name: str
    content: str


@dataclass
class Library:
    """知識庫目錄"""
    name: str
    path: Path
    has_prompt: bool
    prompt_file: Optional[KnowledgeFile] = None
    knowledge_files: list[KnowledgeFile] = field(default_factory=list)


class FileScanner:
    def __init__(self, config: Config):
        self.config = config

    def scan_all(self) -> dict[str, list[Library]]:
        """掃描所有知識庫目錄，返回有/無 prompt 的分組"""
        input_dir = self.config.INPUT_DIR
        with_prompt = []
        without_prompt = []

        for lib_dir in sorted(input_dir.iterdir()):
            if not lib_dir.is_dir():
                continue

            prompt_path = lib_dir / "00_prompt.md"
            has_prompt = prompt_path.exists()

            lib = Library(
                name=lib_dir.name,
                path=lib_dir,
                has_prompt=has_prompt,
            )

            # 讀取 prompt 文件
            if has_prompt:
                lib.prompt_file = self._read_file(prompt_path)

            # 讀取其他 markdown 文件（按文件名排序）
            for md_file in sorted(lib_dir.glob("*.md")):
                if md_file.name == "00_prompt.md":
                    continue
                lib.knowledge_files.append(self._read_file(md_file))

            if has_prompt:
                with_prompt.append(lib)
            else:
                without_prompt.append(lib)

        print(f"  掃描完成：{len(with_prompt)} 個有 prompt，{len(without_prompt)} 個無 prompt")
        return {"with_prompt": with_prompt, "without_prompt": without_prompt}

    def load_example_prompts(self) -> list[KnowledgeFile]:
        """讀取已有的 3 個 prompt 文件作為 few-shot 示例"""
        examples = []
        for lib_name in self.config.LIBRARIES_WITH_PROMPT:
            prompt_path = self.config.INPUT_DIR / lib_name / "00_prompt.md"
            if prompt_path.exists():
                examples.append(self._read_file(prompt_path))
                print(f"  載入示例 prompt：{lib_name}")
        return examples

    def _read_file(self, path: Path) -> KnowledgeFile:
        """讀取單個文件"""
        content = path.read_text(encoding="utf-8")
        return KnowledgeFile(path=path, name=path.name, content=content)
