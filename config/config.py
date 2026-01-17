"""
配置文件
"""
import os
from pathlib import Path

# 项目根目录
BASE_DIR = Path(__file__).parent.parent

# API配置
BASE_URL = "https://orzice.com/workApi/v1/sjz_api"
TOKEN = os.environ.get("ORZICE_TOKEN", "")

# 数据目录
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
HOURLY_DIR = DATA_DIR / "hourly"
DAILY_DIR = DATA_DIR / "daily"
LOG_DIR = BASE_DIR / "logs"

# 确保目录存在
for dir_path in [DATA_DIR, RAW_DIR, HOURLY_DIR, DAILY_DIR, LOG_DIR]:
    dir_path.mkdir(parents=True, exist_ok=True)

# 爬取配置
AMMO_TYPES = "ammo"  # 子弹类型
LIMIT = 200  # 每页数量

# 时间配置 (天数)
DAYS_CONFIG = [1, 7, 30, 60]
