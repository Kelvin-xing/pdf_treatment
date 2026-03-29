"""配置管理模塊"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()


class Config:
    """知識庫優化器配置"""

    # API 配置
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")
    ANTHROPIC_BASE_URL = os.getenv("ANTHROPIC_BASE_URL")

    # 模型配置
    MAIN_MODEL = "claude-sonnet-4-6"  # 主要任務
    FAST_MODEL = "claude-haiku-4-5-20251001"   # 簡單分類

    # 路徑配置
    INPUT_DIR = Path("/Users/mingjiexing/Desktop/ADVchatbot/反家暴资料整合/pdf_treatment/kb_final_v3")
    OUTPUT_DIR = Path("/Users/mingjiexing/Desktop/ADVchatbot/反家暴资料整合/pdf_treatment/kb_final_v3_optimized")

    # 處理配置
    MAX_RETRIES = 3
    TIMEOUT = 300  # 秒

    # 已有 prompt 的知識庫
    LIBRARIES_WITH_PROMPT = [
        "支持性回应与基础认知库",
        "安全与行动资源库",
        "法律与文书库"
    ]
