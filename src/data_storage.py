"""
数据存储模块 - 处理数据的持久化存储
"""
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

import pandas as pd

from config.config import RAW_DIR, HOURLY_DIR, DAILY_DIR

logger = logging.getLogger(__name__)


class DataStorage:
    """数据存储管理器"""

    def __init__(self):
        self.raw_dir = RAW_DIR
        self.hourly_dir = HOURLY_DIR
        self.daily_dir = DAILY_DIR

    def save_ammo_list(self, items: List[Dict], filename: Optional[str] = None) -> str:
        """
        保存子弹物品列表

        Args:
            items: 物品列表
            filename: 文件名(可选)

        Returns:
            保存的文件路径
        """
        if filename is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"ammo_list_{timestamp}.json"

        filepath = self.raw_dir / filename
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(items, f, ensure_ascii=False, indent=2)

        logger.info(f"Saved ammo list to {filepath}")
        return str(filepath)

    def load_ammo_list(self, filename: str = "ammo_list_latest.json") -> List[Dict]:
        """
        加载子弹物品列表

        Args:
            filename: 文件名

        Returns:
            物品列表
        """
        filepath = self.raw_dir / filename
        if not filepath.exists():
            raise FileNotFoundError(f"File not found: {filepath}")

        with open(filepath, 'r', encoding='utf-8') as f:
            items = json.load(f)

        logger.info(f"Loaded {len(items)} items from {filepath}")
        return items

    def save_jsonl(self, filepath: Path, records: List[Dict]) -> None:
        """
        追加保存JSONL格式数据

        Args:
            filepath: 文件路径
            records: 记录列表
        """
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'a', encoding='utf-8') as f:
            for record in records:
                f.write(json.dumps(record, ensure_ascii=False) + '\n')

    def save_hourly_data(self, item_id: int, item_name: str, data: Dict, days: int) -> str:
        """
        保存小时级价格数据

        Args:
            item_id: 物品ID
            item_name: 物品名称
            data: API返回的数据
            days: 天数(1,7,30,60)

        Returns:
            保存的文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"ammo_{item_id}_{item_name}_{days}d_{timestamp}.json"
        filepath = self.hourly_dir / filename

        # 处理数据，解析时间序列
        parsed_data = self._parse_time_series(data, days)

        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(parsed_data, f, ensure_ascii=False, indent=2)

        logger.info(f"Saved hourly data for {item_name} ({days}d) to {filepath}")
        return str(filepath)

    def _parse_time_series(self, data: Dict, days: int) -> Dict:
        """
        解析时间序列数据

        Args:
            data: API返回的数据
            days: 天数

        Returns:
            解析后的数据
        """
        # API返回格式: { "a": "时间字符串", "b": [价格数组], ... }
        result = {
            "days": days,
            "data_points": 0,
            "records": []
        }

        time_str = data.get('a', '')
        price_array = data.get('b', [])

        # 解析时间数据 (根据API文档格式)
        # 如果是小时级数据，需要解析时间字符串
        records = []

        if isinstance(price_array, list) and time_str:
            # 尝试解析时间序列
            for i, price in enumerate(price_array):
                if price is not None:
                    records.append({
                        "index": i,
                        "price": price
                    })

        result['data_points'] = len(records)
        result['records'] = records
        result['raw_a'] = time_str
        result['raw_b'] = price_array

        # 添加max/min信息(如果有)
        if 'max' in data:
            result['max'] = data['max']
        if 'min' in data:
            result['min'] = data['min']
        if 'maxD' in data:
            result['maxD'] = data['maxD']
        if 'minD' in data:
            result['minD'] = data['minD']

        return result

    def save_all_to_csv(self, all_data: List[Dict], days: int) -> str:
        """
        将所有数据保存为CSV

        Args:
            all_data: 所有物品的数据列表
            days: 天数

        Returns:
            文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"ammo_price_summary_{days}d_{timestamp}.csv"
        filepath = self.daily_dir / filename

        # 展开数据为DataFrame
        rows = []
        for item_data in all_data:
            base_info = {
                'item_id': item_data.get('item_id'),
                'name': item_data.get('name'),
                'days': days,
                'current_price': item_data.get('current_price'),
                'max_price': item_data.get('max_price'),
                'min_price': item_data.get('min_price'),
                'data_points': item_data.get('data_points', 0),
                'fetch_time': item_data.get('fetch_time')
            }
            rows.append(base_info)

        df = pd.DataFrame(rows)
        df.to_csv(filepath, index=False, encoding='utf-8-sig')

        logger.info(f"Saved CSV summary to {filepath}")
        return str(filepath)

    def save_raw_snapshot(self, records: List[Dict]) -> str:
        """
        保存原始快照数据(JSONL格式)

        Args:
            records: 记录列表

        Returns:
            文件路径
        """
        date_str = datetime.now().strftime("%Y-%m-%d")
        filepath = self.raw_dir / f"ammo_snapshots_{date_str}.jsonl"
        self.save_jsonl(filepath, records)
        return str(filepath)
