"""Prompt 生成模塊：調用 Anthropic API 生成或優化 prompt 文件"""
import anthropic
from config import Config
from file_scanner import KnowledgeFile, Library
from prompts.generate_prompt import (
    GENERATE_PROMPT_TEMPLATE,
    OPTIMIZE_EXISTING_PROMPT_TEMPLATE,
)


class PromptGenerator:
    def __init__(self, config: Config):
        self.config = config
        self.client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    def generate_new_prompt(
        self,
        library: Library,
        extracted_ai_instructions: list[dict],
        library_purpose: str,
        example_prompts: list[KnowledgeFile],
    ) -> str:
        """為沒有 prompt 的知識庫生成新的 00_prompt.md"""
        print(f"    生成新 prompt：{library.name}")

        # 準備文件列表
        file_list = "\n".join([f"- {kf.name}" for kf in library.knowledge_files])

        # 準備提取的 AI 指令
        ai_instructions_text = self._format_ai_instructions(extracted_ai_instructions)

        # 準備示例 prompt
        examples = {}
        for i, example in enumerate(example_prompts[:3], 1):
            examples[f"example_{i}_name"] = example.name.replace("00_prompt.md", "").strip()
            examples[f"example_{i}_content"] = example.content

        prompt = GENERATE_PROMPT_TEMPLATE.format(
            library_name=library.name,
            file_list=file_list,
            extracted_ai_instructions=ai_instructions_text,
            library_purpose=library_purpose or "（待分析）",
            **examples,
        )

        response = self._api_call_with_retry(
            model=self.config.MAIN_MODEL,
            max_tokens=8192,
            temperature=0.5,  # 稍高溫度以獲得更自然的語言
            messages=[{"role": "user", "content": prompt}],
        )

        return response.content[0].text.strip()

    def optimize_existing_prompt(
        self,
        library: Library,
        extracted_ai_instructions: list[dict],
        prompt_knowledge_content: list[dict],
    ) -> str:
        """優化已有 prompt 的知識庫的 00_prompt.md"""
        print(f"    優化現有 prompt：{library.name}")

        ai_instructions_text = self._format_ai_instructions(extracted_ai_instructions)
        knowledge_to_move_text = self._format_knowledge_content(prompt_knowledge_content)

        prompt = OPTIMIZE_EXISTING_PROMPT_TEMPLATE.format(
            library_name=library.name,
            existing_prompt=library.prompt_file.content,
            extracted_ai_instructions=ai_instructions_text,
            content_to_move_out=knowledge_to_move_text,
        )

        response = self._api_call_with_retry(
            model=self.config.MAIN_MODEL,
            max_tokens=8192,
            temperature=0.5,
            messages=[{"role": "user", "content": prompt}],
        )

        return response.content[0].text.strip()

    def _format_ai_instructions(self, instructions: list[dict]) -> str:
        """格式化 AI 指令列表"""
        if not instructions:
            return "（無提取的 AI 指令）"

        lines = []
        for item in instructions:
            source = item.get("source_file", "未知")
            section = item.get("section", "")
            content = item.get("content", "")
            reason = item.get("reason", "")
            lines.append(f"### 來源：{source} - {section}")
            lines.append(f"**內容**：{content}")
            lines.append(f"**原因**：{reason}")
            lines.append("")
        return "\n".join(lines)

    def _format_knowledge_content(self, knowledge: list[dict]) -> str:
        """格式化知識內容列表"""
        if not knowledge:
            return "（無需移出的知識內容）"

        lines = []
        for item in knowledge:
            source = item.get("source_file", "未知")
            section = item.get("section", "")
            content = item.get("content", "")
            lines.append(f"### 來源：{source} - {section}")
            lines.append(f"{content}")
            lines.append("")
        return "\n".join(lines)

    def _api_call_with_retry(self, **kwargs) -> anthropic.types.Message:
        """帶重試的 API 調用"""
        import time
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
