# 知識庫優化腳本

使用 Anthropic Claude API 自動優化知識庫的提示詞（prompt）文件。

## 功能

1. **對於有 `00_prompt.md` 的知識庫**：
   - 從 prompt 中提取知識性內容（事實、資源列表等），移到知識文件中
   - 從知識文件中提取 AI 行為準則、對話原則等，整合到 prompt 中
   - 優化 prompt 結構，使其更有效地引導 AI 識別用戶需求、給出建議

2. **對於沒有 `00_prompt.md` 的知識庫**：
   - 從知識文件中提取 AI 原則性、行為準則性、角色性內容
   - 參照現有優秀 prompt 的格式，生成新的 `00_prompt.md`

3. **使用先進的 Prompt Engineering 技術**：
   - Few-shot Learning：使用現有優秀 prompt 作為示例
   - Chain of Thought：引導 AI 逐步思考和分析
   - Prompt Chaining：將複雜任務拆分為多個 API 調用

## 安裝

```bash
# 安裝依賴
pip install -r requirements.txt

# 設置 API 密鑰
export ANTHROPIC_API_KEY='your-api-key-here'
```

## 使用

```bash
cd /Users/mingjiexing/Desktop/ADVchatbot/反家暴资料整合/pdf_treatment/kb_optimizer
python main.py
```

## 輸出

- 優化後的知識庫將輸出到 `kb_final_v3_optimized/` 目錄
- 處理報告保存在 `kb_final_v3_optimized/processing_report.md`

## 配置

在 `config.py` 中可以修改：
- 輸入/輸出目錄路徑
- 使用的 Claude 模型（默認：claude-sonnet-4-6）
- API 調用重試次數

## 架構

```
kb_optimizer/
├── config.py              # 配置管理
├── file_scanner.py        # 文件掃描
├── content_analyzer.py    # 內容分析（調用 API）
├── prompt_generator.py    # Prompt 生成（調用 API）
├── file_writer.py         # 文件輸出
├── prompts/              # Prompt 模板
│   ├── analyze_content.py
│   ├── generate_prompt.py
│   └── optimize_knowledge.py
└── main.py               # 主程序
```

## 預期成本

- 每個知識庫約 3-5 次 API 調用
- 6 個知識庫總計約 18-30 次調用
- 預計總 token 數：50,000-120,000
- 使用 Claude Sonnet 4.6：約 $0.60-$1.80

## 注意事項

- 腳本不會修改原始文件，所有輸出都在新目錄中
- 處理過程中會顯示詳細的進度信息
- 如果 API 調用失敗，會自動重試最多 3 次
