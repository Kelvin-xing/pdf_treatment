#!/bin/bash
# PDF / EPUB 轉 Markdown 腳本
# 用法:
#   轉換單個檔案:  ./convert_to_md.sh input.pdf
#   轉換整個資料夾: ./convert_to_md.sh /path/to/folder
#
# PDF  → 使用 pymupdf4llm (保留排版、表格)
# EPUB → 使用 pandoc

# 環境變數:
#   OUTPUT_DIR=/path/to/output  (預設: 原檔旁)
#   PAGES=0-9                   (僅 PDF，指定頁碼範圍，從 0 開始)
#   OCR=1                       (啟用 OCR 模式，適合中文 PDF 亂碼時使用)
#   OCR_LANG=chi_sim            (OCR 語言，預設 chi_sim 簡體中文，chi_tra 繁體中文)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
OUTPUT_DIR="${OUTPUT_DIR:-}"
PAGES="${PAGES:-}"
OCR="${OCR:-0}"
OCR_LANG="${OCR_LANG:-chi_sim}"

# 自動啟用腳本旁的虛擬環境
if [[ -f "$SCRIPT_DIR/.venv/bin/activate" ]]; then
    source "$SCRIPT_DIR/.venv/bin/activate"
fi

convert_pdf() {
    local input="$1"
    local basename_no_ext="${input%.*}"
    local output

    if [[ -n "$OUTPUT_DIR" ]]; then
        mkdir -p "$OUTPUT_DIR"
        output="$OUTPUT_DIR/$(basename "$basename_no_ext").md"
    else
        output="${basename_no_ext}.md"
    fi

    echo "  [PDF→MD] $(basename "$input")"

    local ocr_flag=""
    if [[ "$OCR" == "1" ]]; then
        ocr_flag="--ocr"
    fi

    local pages_flag=""
    if [[ -n "$PAGES" ]]; then
        pages_flag="--pages $PAGES"
    fi

    python3 "$SCRIPT_DIR/converter.py" "$input" "$output" \
        --format pdf --lang "$OCR_LANG" $ocr_flag $pages_flag

    if [[ -f "$output" ]]; then
        local size
        size=$(stat -f%z "$output" 2>/dev/null || stat -c%s "$output" 2>/dev/null)
        echo "    → 完成: $(basename "$output") ($(numfmt --to=iec "$size" 2>/dev/null || echo "${size} bytes"))"
    else
        echo "    → [錯誤] 轉換失敗"
    fi
}

convert_epub() {
    local input="$1"
    local basename_no_ext="${input%.*}"
    local output

    if [[ -n "$OUTPUT_DIR" ]]; then
        mkdir -p "$OUTPUT_DIR"
        output="$OUTPUT_DIR/$(basename "$basename_no_ext").md"
    else
        output="${basename_no_ext}.md"
    fi

    echo "  [EPUB→MD] $(basename "$input")"

    if ! command -v pandoc &>/dev/null; then
        echo "    → [錯誤] 需要安裝 pandoc: brew install pandoc"
        return 1
    fi

    python3 "$SCRIPT_DIR/converter.py" "$input" "$output" --format epub

    if [[ -f "$output" ]]; then
        local size
        size=$(stat -f%z "$output" 2>/dev/null || stat -c%s "$output" 2>/dev/null)
        echo "    → 完成: $(basename "$output") ($(numfmt --to=iec "$size" 2>/dev/null || echo "${size} bytes"))"
    else
        echo "    → [錯誤] 轉換失敗"
    fi
}

convert_file() {
    local input="$1"
    local ext="${input##*.}"
    ext=$(echo "$ext" | tr '[:upper:]' '[:lower:]')

    case "$ext" in
        pdf)  convert_pdf "$input" ;;
        epub) convert_epub "$input" ;;
        *)    echo "  [跳過] 不支援的格式: $(basename "$input")" ;;
    esac
}

main() {
    if [[ $# -eq 0 ]]; then
        echo "用法: $0 <pdf/epub檔案或資料夾> [檔案或資料夾...]"
        echo ""
        echo "環境變數:"
        echo "  OUTPUT_DIR=/path/to/output   (預設: 原檔旁)"
        echo "  PAGES=0-9                    (僅 PDF，頁碼範圍，從 0 開始)"
        echo "  OCR=1                        (啟用 OCR，適合中文亂碼的 PDF)"
        echo "  OCR_LANG=chi_sim                 (OCR 語言: chi_sim/chi_tra)"
        exit 1
    fi

    echo "=== PDF/EPUB → Markdown 轉換工具 ==="
    echo ""

    for target in "$@"; do
        if [[ -d "$target" ]]; then
            echo "處理資料夾: $target"
            find "$target" -maxdepth 1 -type f \( -name "*.pdf" -o -name "*.PDF" -o -name "*.epub" -o -name "*.EPUB" \) -print0 | sort -z | \
                while IFS= read -r -d '' file; do
                    convert_file "$file"
                done
        elif [[ -f "$target" ]]; then
            convert_file "$target"
        else
            echo "[錯誤] 找不到: $target"
        fi
    done

    echo ""
    echo "=== 完成 ==="
}

main "$@"
