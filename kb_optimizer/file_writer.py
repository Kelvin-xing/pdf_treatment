"""文件輸出模塊：將優化後的文件寫入輸出目錄，並生成處理報告"""
import time
import anthropic
from pathlib import Path
from datetime import datetime
from config import Config
from file_scanner import KnowledgeFile, Library
from prompts.optimize_knowledge import (
    OPTIMIZE_KNOWLEDGE_PROMPT,
    ADD_KNOWLEDGE_TO_FILE_PROMPT,
)


class FileWriter:
    def __init__(self, config: Config):
        self.config = config
        self.client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
        self.report_entries = []
        self.start_time = datetime.now()

    def setup_output_dir(self):
        """創建輸出目錄結構"""
        self.config.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        print(f"  輸出目錄：{self.config.OUTPUT_DIR}")

    def write_prompt(self, library: Library, prompt_content: str):
        """寫入 prompt 文件"""
        lib_output_dir = self.config.OUTPUT_DIR / library.name
        lib_output_dir.mkdir(parents=True, exist_ok=True)

        output_path = lib_output_dir / "00_prompt.md"
        output_path.write_text(prompt_content, encoding="utf-8")
        print(f"    已寫入：{output_path.relative_to(self.config.OUTPUT_DIR)}")

    def optimize_and_write_knowledge_files(
        self,
        library: Library,
        analysis_results: dict,
    ):
        """優化知識文件並寫入輸出目錄"""
        lib_output_dir = self.config.OUTPUT_DIR / library.name
        lib_output_dir.mkdir(parents=True, exist_ok=True)

        # 計算每個文件被提取走的 AI 指令
        extracted_per_file = {}
        for item in analysis_results.get("all_ai_instructions", []):
            source = item.get("source_file", "")
            if source not in extracted_per_file:
                extracted_per_file[source] = []
            extracted_per_file[source].append(item)

        # 計算從 prompt 中應移入知識文件的內容
        prompt_knowledge = analysis_results.get("prompt_knowledge_content", [])

        for kf in library.knowledge_files:
            extracted = extracted_per_file.get(kf.name, [])
            # 找出應加入此文件的 prompt 知識（按主題匹配，簡單策略：全部加到第一個文件）
            knowledge_to_add = []

            print(f"      優化文件：{kf.name}")

            if extracted or prompt_knowledge:
                optimized_content = self._optimize_knowledge_file(
                    kf=kf,
                    library_name=library.name,
                    extracted_ai_instructions=extracted,
                )
            else:
                # 無需修改，直接複製
                optimized_content = kf.content

            # 如果有 prompt 知識需要加入（只加入到第一個文件一次）
            if prompt_knowledge and kf == library.knowledge_files[0]:
                optimized_content = self._add_knowledge_to_file(
                    file_name=kf.name,
                    library_name=library.name,
                    existing_content=optimized_content,
                    knowledge_to_add=prompt_knowledge,
                )

            output_path = lib_output_dir / kf.name
            output_path.write_text(optimized_content, encoding="utf-8")
            print(f"    已寫入：{output_path.relative_to(self.config.OUTPUT_DIR)}")

    def _optimize_knowledge_file(
        self,
        kf: KnowledgeFile,
        library_name: str,
        extracted_ai_instructions: list[dict],
    ) -> str:
        """調用 API 優化知識文件，移除已提取的 AI 指令"""
        if not extracted_ai_instructions:
            return kf.content

        extracted_text = "\n\n".join([
            f"**{item.get('section', '')}**：{item.get('content', '')}"
            for item in extracted_ai_instructions
        ])

        prompt = OPTIMIZE_KNOWLEDGE_PROMPT.format(
            file_name=kf.name,
            library_name=library_name,
            original_content=kf.content,
            extracted_content=extracted_text,
        )

        response = self._api_call_with_retry(
            model=self.config.MAIN_MODEL,
            max_tokens=8192,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    def _add_knowledge_to_file(
        self,
        file_name: str,
        library_name: str,
        existing_content: str,
        knowledge_to_add: list[dict],
    ) -> str:
        """調用 API 將知識內容加入文件"""
        if not knowledge_to_add:
            return existing_content

        knowledge_text = "\n\n".join([
            f"**{item.get('section', '')}**（來源：{item.get('source_file', '')}）：\n{item.get('content', '')}"
            for item in knowledge_to_add
        ])

        prompt = ADD_KNOWLEDGE_TO_FILE_PROMPT.format(
            file_name=file_name,
            library_name=library_name,
            existing_content=existing_content,
            knowledge_to_add=knowledge_text,
        )

        response = self._api_call_with_retry(
            model=self.config.MAIN_MODEL,
            max_tokens=8192,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    def record_library_result(
        self,
        library: Library,
        is_new_prompt: bool,
        analysis_results: dict,
        new_prompt_content: str,
    ):
        """記錄處理結果用於生成報告"""
        self.report_entries.append({
            "library_name": library.name,
            "is_new_prompt": is_new_prompt,
            "ai_instructions_count": len(analysis_results.get("all_ai_instructions", [])),
            "knowledge_moved_out_count": len(analysis_results.get("prompt_knowledge_content", [])),
            "new_prompt_lines": len(new_prompt_content.splitlines()),
            "original_prompt_lines": len(library.prompt_file.content.splitlines()) if library.prompt_file else 0,
            "knowledge_files_count": len(library.knowledge_files),
        })

    def generate_report(self):
        """生成處理報告"""
        elapsed = (datetime.now() - self.start_time).seconds
        report_lines = [
            "# 知識庫優化處理報告",
            "",
            f"生成時間：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"處理耗時：{elapsed} 秒",
            "",
            "## 處理統計",
            "",
            f"- 總知識庫數：{len(self.report_entries)}",
            f"- 新生成 prompt：{sum(1 for e in self.report_entries if e['is_new_prompt'])} 個",
            f"- 優化現有 prompt：{sum(1 for e in self.report_entries if not e['is_new_prompt'])} 個",
            "",
            "## 各庫處理詳情",
            "",
        ]

        for entry in self.report_entries:
            report_lines.extend([
                f"### {entry['library_name']}",
                "",
            ])
            if entry["is_new_prompt"]:
                report_lines.extend([
                    f"- 操作：**新生成 prompt**",
                    f"- 從知識文件提取的 AI 指令：{entry['ai_instructions_count']} 條",
                    f"- 生成的 prompt 行數：{entry['new_prompt_lines']} 行",
                    f"- 優化的知識文件：{entry['knowledge_files_count']} 個",
                    "",
                ])
            else:
                report_lines.extend([
                    f"- 操作：**優化現有 prompt**",
                    f"- 原 prompt 行數：{entry['original_prompt_lines']} 行",
                    f"- 優化後 prompt 行數：{entry['new_prompt_lines']} 行",
                    f"- 從知識文件提取的 AI 指令：{entry['ai_instructions_count']} 條",
                    f"- 從 prompt 移到知識文件的內容：{entry['knowledge_moved_out_count']} 條",
                    f"- 優化的知識文件：{entry['knowledge_files_count']} 個",
                    "",
                ])

        report_path = self.config.OUTPUT_DIR / "processing_report.md"
        report_path.write_text("\n".join(report_lines), encoding="utf-8")
        print(f"\n  處理報告已保存：{report_path}")

    def _api_call_with_retry(self, **kwargs) -> anthropic.types.Message:
        """帶重試的 API 調用"""
        last_error = None
        for attempt in range(self.config.MAX_RETRIES):
            try:
                return self.client.messages.create(**kwargs)
            except anthropic.APIError as e:
                last_error = e
                if attempt < self.config.MAX_RETRIES - 1:
                    wait = 2 ** attempt
                    print(f"        API 錯誤，{wait}s 後重試（{attempt + 1}/{self.config.MAX_RETRIES}）...")
                    time.sleep(wait)
        raise last_error
