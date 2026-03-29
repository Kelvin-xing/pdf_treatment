#!/usr/bin/env python3
"""PDF/EPUB 轉 Markdown 的 Python 核心邏輯"""
import sys
import os
import argparse

def convert_pdf_direct(input_path, output_path, pages=None):
    """直接提取 PDF 文字轉 Markdown"""
    import pymupdf4llm
    md_text = pymupdf4llm.to_markdown(input_path, pages=pages)
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(md_text)

def merge_broken_paragraphs(text):
    """合併被頁面/欄位截斷的段落。
    
    處理邏輯：
    1. 先清理 OCR 產生的雜訊（頁碼、頁眉頁腳等）
    2. 將連續非空行視為同一段落
    3. 如果上一段末尾不是句末標點，且下段開頭不像新段落/標題，就跨段合併
    """
    import re
    
    # 移除 OCR 產生的分隔線（前後可能有多個空行）
    text = re.sub(r'\n\s*-{3,}\s*\n', '\n', text)
    text = re.sub(r'\n\s*-{3,}\s*\n', '\n', text)  # 再跑一次處理殘留
    # 移除只有短橫線或符號的行
    text = re.sub(r'\n\s*[—\-_=]{2,}\s*\n', '\n', text)
    # 移除孤立的短雜訊（如單個符號「《」「了」）
    text = re.sub(r'\n\s*[《》「」\(\)（）了]{1,2}\s*\n', '\n', text)
    # 壓縮多個連續空行為最多兩個
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    lines = text.split('\n')
    
    # 句末標點（表示一句話結束）
    sentence_end_re = re.compile(r'[。！？；…」』）\)\."\'"!?;:：]$')
    # 看起來像標題的行（短且無標點結尾）
    heading_re = re.compile(r'^(#{1,6}\s|第[一二三四五六七八九十\d]+[章节部篇])')
    # 看起來像新主題/問題的行
    new_topic_re = re.compile(r'^[A-Z\u4e00-\u9fff].{0,20}[?？]')
    
    # 第一步：把文字分成段落（以空行分隔）
    paragraphs = []
    current_para = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current_para:
                paragraphs.append(current_para)
                current_para = []
        else:
            current_para.append(stripped)
    if current_para:
        paragraphs.append(current_para)
    
    # 第二步：段落內的行合併，並過濾掉雜訊段落
    merged_paras = []
    # 雜訊段落：純符號、分隔線、頁碼、極短的頁眉頁腳
    noise_re = re.compile(r'^[\s\-_=—《》「」\(\)（）\d\.了]*$')
    for para_lines in paragraphs:
        text_block = ''.join(para_lines)
        # 跳過純雜訊段落
        if noise_re.match(text_block):
            continue
        # 跳過極短的行（可能是頁眉頁腳）
        if len(text_block) <= 3 and not re.search(r'[\u4e00-\u9fff]{2,}', text_block):
            continue
        merged_paras.append(text_block)
    
    # 第三步：嘗試跨段落合併
    # 如果上一段不以句末標點結尾，且下一段不像新的章節/標題/問題，就合併
    result = []
    i = 0
    while i < len(merged_paras):
        para = merged_paras[i]
        
        while (i + 1 < len(merged_paras)
               and not sentence_end_re.search(para)
               and not heading_re.match(merged_paras[i + 1])
               and not new_topic_re.match(merged_paras[i + 1])):
            i += 1
            para += merged_paras[i]
        
        result.append(para)
        i += 1
    
    return '\n\n'.join(result)


def convert_pdf_ocr(input_path, output_path, pages=None, lang='chi_sim'):
    """OCR 模式轉換 PDF - 左右分欄處理"""
    import pymupdf
    import subprocess
    import uuid
    from PIL import Image

    doc = pymupdf.open(input_path)
    page_list = pages if pages else list(range(len(doc)))
    all_text = []
    tmp_dir = os.path.expanduser('~')

    for pg_num in page_list:
        page = doc[pg_num]
        full_pix = page.get_pixmap(dpi=300)
        w, h = full_pix.width, full_pix.height

        # 先存完整頁面圖片，再用 Pillow 裁切
        uid = uuid.uuid4().hex[:8]
        full_img_path = os.path.join(tmp_dir, f'_ocr_full_{uid}.png')
        full_pix.save(full_img_path)
        img = Image.open(full_img_path)

        # 裁切上下邊距（去掉頁眉頁腳，上 7% 下 7%）
        top_margin = int(h * 0.07)
        bottom_margin = int(h * 0.93)

        # 分成左右兩欄（留足內邊距，避免截斷邊緣文字）
        mid = w // 2
        left_pad = int(w * 0.03)   # 左側留白
        gap = int(w * 0.01)        # 中間間距（縮小以保留更多文字）
        right_pad = int(w * 0.03)  # 右側留白

        crops = [
            (left_pad, top_margin, mid - gap, bottom_margin),           # 左欄
            (mid + gap, top_margin, w - right_pad, bottom_margin),      # 右欄
        ]

        for crop_box in crops:
            cropped = img.crop(crop_box)
            crop_uid = uuid.uuid4().hex[:8]
            crop_path = os.path.join(tmp_dir, f'_ocr_crop_{crop_uid}.png')
            out_base = os.path.join(tmp_dir, f'_ocr_crop_{crop_uid}')
            cropped.save(crop_path)

            subprocess.run(
                ['tesseract', crop_path, out_base, '-l', lang, '--psm', '6'],
                capture_output=True
            )

            out_txt = out_base + '.txt'
            if os.path.exists(out_txt):
                with open(out_txt, 'r', encoding='utf-8') as f:
                    text = f.read().strip()
                if text:
                    all_text.append(text)
                os.unlink(out_txt)
            if os.path.exists(crop_path):
                os.unlink(crop_path)

        os.unlink(full_img_path)

    doc.close()

    # 用雙換行連接所有欄位文字
    raw_text = '\n\n'.join(all_text)
    # 後處理：合併被截斷的段落
    md_text = merge_broken_paragraphs(raw_text)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(md_text)

def convert_epub(input_path, output_path):
    """使用 pandoc 轉換 EPUB"""
    import subprocess
    subprocess.run(
        ['pandoc', input_path, '-t', 'markdown', '-o', output_path, '--wrap=none'],
        check=True
    )

def parse_pages(pages_str):
    """解析頁碼字串，如 '0-9' 或 '1,3,5'"""
    if not pages_str:
        return None
    parts = pages_str.split('-')
    if len(parts) == 2:
        return list(range(int(parts[0]), int(parts[1]) + 1))
    return [int(p) for p in pages_str.split(',')]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('input', help='Input file path')
    parser.add_argument('output', help='Output file path')
    parser.add_argument('--ocr', action='store_true', help='Enable OCR mode')
    parser.add_argument('--lang', default='chi_sim', help='OCR language')
    parser.add_argument('--pages', default='', help='Page range (e.g. 0-9)')
    parser.add_argument('--format', default='pdf', help='Input format: pdf or epub')
    args = parser.parse_args()

    pages = parse_pages(args.pages)

    if args.format == 'epub':
        convert_epub(args.input, args.output)
    elif args.ocr:
        convert_pdf_ocr(args.input, args.output, pages=pages, lang=args.lang)
    else:
        convert_pdf_direct(args.input, args.output, pages=pages)

if __name__ == '__main__':
    main()
