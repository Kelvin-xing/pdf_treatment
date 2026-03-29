"""內容分析模塊：調用 Anthropic API 分析文件內容，區分 AI 指令和知識內容"""
import json
import time
import anthropic
from config import Config
from file_scanner import KnowledgeFile, Library
from prompts.analyze_content import ANALYZE_CONTENT_PROMPT


class ContentAnalyzer:
    def __init__(self, config: Config):
        self.config = config
        self.client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

    def analyze_library(self, library: Library) -> dict:
        """
        分析整個知識庫，返回：
        - 各文件的分析結果
        - 彙總的 AI 指令清單
        - 彙總的知識內容清單
        - 如有 prompt，分析 prompt 中的知識性內容
        """
        print(f"    分析知識庫：{library.name}")
        results = {
            "library_name": library.name,
            "file_analyses": [],
            "all_ai_instructions": [],
            "all_knowledge_content": [],
            "prompt_knowledge_content": [],  # 從 prompt 中發現的知識性內容
            "library_purpose": "",
        }

        # 分析各知識文件
        for kf in library.knowledge_files:
            print(f"      分析文件：{kf.name}")
            analysis = self._analyze_file(kf, library.name)
            results["file_analyses"].append({
                "file_name": kf.name,
                "analysis": analysis
            })
            # 彙總 AI 指令
            for item in analysis.get("ai_instructions", []):
                item["source_file"] = kf.name
                results["all_ai_instructions"].append(item)
            # 彙總知識內容
            for item in analysis.get("knowledge_content", []):
                item["source_file"] = kf.name
                results["all_knowledge_content"].append(item)
            # 處理模糊內容（按建議分類）
            for item in analysis.get("ambiguous", []):
                item["source_file"] = kf.name
                if item.get("recommendation") == "AI指令":
                    results["all_ai_instructions"].append(item)
                else:
                    results["all_knowledge_content"].append(item)
            # 取第一個文件的 library_purpose
            if not results["library_purpose"] and analysis.get("library_purpose"):
                results["library_purpose"] = analysis["library_purpose"]

        # 如果有現有 prompt，分析其中的知識性內容
        if library.prompt_file:
            print(f"      分析現有 prompt：{library.prompt_file.name}")
            prompt_analysis = self._analyze_file(library.prompt_file, library.name)
            for item in prompt_analysis.get("knowledge_content", []):
                item["source_file"] = library.prompt_file.name
                results["prompt_knowledge_content"].append(item)
            for item in prompt_analysis.get("ambiguous", []):
                item["source_file"] = library.prompt_file.name
                if item.get("recommendation") == "知識內容":
                    results["prompt_knowledge_content"].append(item)

        return results

    def _analyze_file(self, kf: KnowledgeFile, library_name: str) -> dict:
        """分析單個文件，返回分類結果"""
        prompt = ANALYZE_CONTENT_PROMPT.format(
            library_name=library_name,
            file_name=kf.name,
            content=kf.content,
        )

        response = self._api_call_with_retry(
            model=self.config.MAIN_MODEL,
            max_tokens=4096,
            messages=[{"role": "user", "content": prompt}],
        )

        text = response.content[0].text.strip()
        # 如果輸出帶有 markdown 代碼塊，去掉
        if text.startswith("```"):
            text = text.split("```", 2)[1]
            if text.startswith("json"):
                text = text[4:]
            text = text.rsplit("```", 1)[0].strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            print(f"        警告：JSON 解析失敗，嘗試修復...")
            # 嘗試找到 JSON 對象
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end])
                except json.JSONDecodeError:
                    pass
            print(f"        錯誤：無法解析 JSON，返回空結果")
            return {"ai_instructions": [], "knowledge_content": [], "ambiguous": [], "library_purpose": ""}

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
