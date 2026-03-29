"""知識庫優化主程序：調用 Anthropic API 優化知識庫的 prompt 文件"""
import sys
from config import Config
from file_scanner import FileScanner
from content_analyzer import ContentAnalyzer
from prompt_generator import PromptGenerator
from file_writer import FileWriter


def process_library_with_prompt(
    library,
    analyzer: ContentAnalyzer,
    generator: PromptGenerator,
    writer: FileWriter,
):
    """處理有 prompt 的知識庫：優化現有 prompt，重組內容"""
    print(f"\n  處理知識庫：{library.name}（有現有 prompt）")

    # 1. 分析所有文件內容
    analysis_results = analyzer.analyze_library(library)

    # 2. 生成優化後的 prompt
    new_prompt = generator.optimize_existing_prompt(
        library=library,
        extracted_ai_instructions=analysis_results["all_ai_instructions"],
        prompt_knowledge_content=analysis_results["prompt_knowledge_content"],
    )

    # 3. 寫入新 prompt
    writer.write_prompt(library, new_prompt)

    # 4. 優化並寫入知識文件
    writer.optimize_and_write_knowledge_files(library, analysis_results)

    # 5. 記錄結果
    writer.record_library_result(
        library=library,
        is_new_prompt=False,
        analysis_results=analysis_results,
        new_prompt_content=new_prompt,
    )


def process_library_without_prompt(
    library,
    analyzer: ContentAnalyzer,
    generator: PromptGenerator,
    writer: FileWriter,
    example_prompts,
):
    """處理無 prompt 的知識庫：生成新 prompt"""
    print(f"\n  處理知識庫：{library.name}（無 prompt，將生成新的）")

    # 1. 分析所有文件內容
    analysis_results = analyzer.analyze_library(library)

    # 2. 生成新 prompt
    new_prompt = generator.generate_new_prompt(
        library=library,
        extracted_ai_instructions=analysis_results["all_ai_instructions"],
        library_purpose=analysis_results["library_purpose"],
        example_prompts=example_prompts,
    )

    # 3. 寫入新 prompt
    writer.write_prompt(library, new_prompt)

    # 4. 優化並寫入知識文件
    writer.optimize_and_write_knowledge_files(library, analysis_results)

    # 5. 記錄結果
    writer.record_library_result(
        library=library,
        is_new_prompt=True,
        analysis_results=analysis_results,
        new_prompt_content=new_prompt,
    )


def main():
    """主程序入口"""
    import argparse
    parser = argparse.ArgumentParser(description="知識庫優化腳本")
    parser.add_argument(
        "--only",
        metavar="LIBRARY_NAME",
        help="只處理指定名稱的知識庫（部分匹配）",
    )
    args = parser.parse_args()

    print("=" * 60)
    print("知識庫優化腳本啟動")
    if args.only:
        print(f"過濾器：只處理包含 '{args.only}' 的知識庫")
    print("=" * 60)

    # 1. 初始化配置和模塊
    config = Config()

    if not config.ANTHROPIC_API_KEY:
        print("\n錯誤：未設置 ANTHROPIC_API_KEY 環境變量")
        print("請設置環境變量：export ANTHROPIC_API_KEY='your-api-key'")
        sys.exit(1)

    scanner = FileScanner(config)
    analyzer = ContentAnalyzer(config)
    generator = PromptGenerator(config)
    writer = FileWriter(config)

    # 2. 設置輸出目錄
    print("\n設置輸出目錄...")
    writer.setup_output_dir()

    # 3. 掃描知識庫
    print("\n掃描知識庫目錄...")
    libraries = scanner.scan_all()

    # 4. 讀取示例 prompt（用於 few-shot learning）
    print("\n讀取示例 prompt（用於 few-shot learning）...")
    example_prompts = scanner.load_example_prompts()
    print(f"  載入了 {len(example_prompts)} 個示例 prompt")

    # 應用 --only 過濾器
    if args.only:
        libraries["with_prompt"] = [
            lib for lib in libraries["with_prompt"] if args.only in lib.name
        ]
        libraries["without_prompt"] = [
            lib for lib in libraries["without_prompt"] if args.only in lib.name
        ]
        total = len(libraries["with_prompt"]) + len(libraries["without_prompt"])
        print(f"\n過濾後：共 {total} 個知識庫待處理")

    # 5. 處理有 prompt 的知識庫
    print("\n" + "=" * 60)
    print("階段 1：處理有 prompt 的知識庫")
    print("=" * 60)
    for library in libraries["with_prompt"]:
        try:
            process_library_with_prompt(
                library, analyzer, generator, writer
            )
        except Exception as e:
            print(f"\n  錯誤：處理 {library.name} 時出錯：{e}")
            import traceback
            traceback.print_exc()

    # 6. 處理無 prompt 的知識庫
    print("\n" + "=" * 60)
    print("階段 2：處理無 prompt 的知識庫")
    print("=" * 60)
    for library in libraries["without_prompt"]:
        try:
            process_library_without_prompt(
                library, analyzer, generator, writer, example_prompts
            )
        except Exception as e:
            print(f"\n  錯誤：處理 {library.name} 時出錯：{e}")
            import traceback
            traceback.print_exc()

    # 7. 生成處理報告
    print("\n" + "=" * 60)
    print("生成處理報告")
    print("=" * 60)
    writer.generate_report()

    print("\n" + "=" * 60)
    print("處理完成！")
    print("=" * 60)
    print(f"\n輸出目錄：{config.OUTPUT_DIR}")
    print(f"處理報告：{config.OUTPUT_DIR / 'processing_report.md'}")


if __name__ == "__main__":
    main()
