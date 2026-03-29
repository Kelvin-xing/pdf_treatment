#!/bin/bash
# PDF 壓縮腳本 - 使用 Ghostscript
# 用法:
#   壓縮單個檔案:  ./compress_pdf.sh input.pdf
#   壓縮整個資料夾: ./compress_pdf.sh /path/to/pdf/folder
#
# 壓縮等級 (可透過環境變數 QUALITY 設定):
#   screen   - 最小檔案 (72 dpi)，適合螢幕閱讀
#   ebook    - 中等品質 (150 dpi)，適合電子書 [預設]
#   printer  - 高品質 (300 dpi)，適合列印
#   prepress - 最高品質，適合印刷

set -euo pipefail

QUALITY="${QUALITY:-ebook}"
OUTPUT_DIR="${OUTPUT_DIR:-}"  # 留空則在原檔旁產生 _compressed 檔案

compress_pdf() {
    local input="$1"
    local original_size output output_size savings_pct

    if [[ ! -f "$input" ]]; then
        echo "  [跳過] 不是檔案: $input"
        return
    fi

    if [[ "${input##*.}" != "pdf" && "${input##*.}" != "PDF" ]]; then
        echo "  [跳過] 非 PDF: $input"
        return
    fi

    original_size=$(stat -f%z "$input" 2>/dev/null || stat -c%s "$input" 2>/dev/null)

    if [[ -n "$OUTPUT_DIR" ]]; then
        mkdir -p "$OUTPUT_DIR"
        output="$OUTPUT_DIR/$(basename "$input")"
    else
        output="${input%.pdf}_compressed.pdf"
        output="${output%.PDF}_compressed.pdf"
    fi

    echo "  壓縮中: $(basename "$input") ($(numfmt --to=iec "$original_size" 2>/dev/null || echo "${original_size} bytes"))"

    gs -sDEVICE=pdfwrite \
       -dCompatibilityLevel=1.4 \
       -dPDFSETTINGS="/$QUALITY" \
       -dNOPAUSE \
       -dBATCH \
       -dQUIET \
       -sOutputFile="$output" \
       "$input"

    if [[ -f "$output" ]]; then
        output_size=$(stat -f%z "$output" 2>/dev/null || stat -c%s "$output" 2>/dev/null)
        if [[ "$original_size" -gt 0 ]]; then
            savings_pct=$(( (original_size - output_size) * 100 / original_size ))
        else
            savings_pct=0
        fi

        # 如果壓縮後反而更大，保留原檔
        if [[ "$output_size" -ge "$original_size" ]]; then
            echo "    → 壓縮後無縮小，已移除壓縮檔"
            rm -f "$output"
        else
            echo "    → 完成: $(numfmt --to=iec "$output_size" 2>/dev/null || echo "${output_size} bytes") (節省 ${savings_pct}%)"
        fi
    else
        echo "    → [錯誤] 壓縮失敗"
    fi
}

main() {
    if [[ $# -eq 0 ]]; then
        echo "用法: $0 <pdf檔案或資料夾> [pdf檔案或資料夾...]"
        echo ""
        echo "環境變數:"
        echo "  QUALITY=screen|ebook|printer|prepress  (預設: ebook)"
        echo "  OUTPUT_DIR=/path/to/output              (預設: 原檔旁)"
        exit 1
    fi

    echo "=== PDF 壓縮工具 ==="
    echo "壓縮品質: $QUALITY"
    echo ""

    for target in "$@"; do
        if [[ -d "$target" ]]; then
            echo "處理資料夾: $target"
            find "$target" -maxdepth 1 -type f \( -name "*.pdf" -o -name "*.PDF" \) -print0 | \
                while IFS= read -r -d '' file; do
                    compress_pdf "$file"
                done
        elif [[ -f "$target" ]]; then
            compress_pdf "$target"
        else
            echo "[錯誤] 找不到: $target"
        fi
    done

    echo ""
    echo "=== 完成 ==="
}

main "$@"
