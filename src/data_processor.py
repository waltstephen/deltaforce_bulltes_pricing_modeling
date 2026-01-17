"""
数据处理模块 - 将爬取的数据转换为时间序列格式
"""
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pandas as pd
import numpy as np

from config.config import HOURLY_DIR, DAILY_DIR

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DataProcessor:
    """数据处理器"""

    def __init__(self):
        self.hourly_dir = HOURLY_DIR
        self.daily_dir = DAILY_DIR

    def load_hourly_file(self, filepath: str) -> Dict:
        """加载小时级数据文件"""
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)

    def parse_time_series_from_api(self, api_data: Dict, days: int) -> pd.DataFrame:
        """
        将API返回的数据解析为时间序列DataFrame

        API返回格式:
        {
            "a": "时间字符串",  // 如 "17/16 17:17" 表示月/日 时:分
            "b": [价格数组],
            ...
        }

        Args:
            api_data: API返回的数据
            days: 天数

        Returns:
            包含时间戳和价格的DataFrame
        """
        time_str = api_data.get('a', '')
        prices = api_data.get('b', [])

        if not prices:
            return pd.DataFrame(columns=['timestamp', 'price'])

        # 解析时间字符串并生成时间序列
        timestamps = self._generate_timestamps(time_str, len(prices), days)

        df = pd.DataFrame({
            'timestamp': timestamps,
            'price': prices
        })
        df['price'] = df['price'].astype(float)

        # 添加统计信息
        if 'max' in api_data:
            df.attrs['max'] = api_data['max']
        if 'min' in api_data:
            df.attrs['min'] = api_data['min']
        if 'maxD' in api_data:
            df.attrs['maxD'] = api_data['maxD']
        if 'minD' in api_data:
            df.attrs['minD'] = api_data['minD']

        return df

    def _generate_timestamps(self, time_str: str, count: int, days: int) -> List[datetime]:
        """
        根据API返回的时间字符串生成时间序列

        Args:
            time_str: API返回的时间字符串
            count: 数据点数量
            days: 天数

        Returns:
            时间戳列表
        """
        timestamps = []

        # API返回的a字段格式通常是 "17/16 17:17" 表示月/日 时:分
        # 这表示最新数据的时间点

        try:
            # 解析最新数据时间
            now = datetime.now()

            # 根据天数计算间隔
            # day接口返回的数据点: 1天=24点, 7天=168点, 30天=720点, 60天=1440点
            # 通常是每小时一个点
            if count <= 24:
                interval_hours = 1
            elif count <= 168:
                interval_hours = 1
            elif count <= 720:
                interval_hours = 1
            else:
                interval_hours = 1

            # 从最新时间倒推
            for i in range(count):
                # 索引0是最新的，索引count-1是最老的
                hours_ago = (count - 1 - i) * interval_hours
                ts = now - timedelta(hours=hours_ago)
                timestamps.append(ts)

        except Exception as e:
            logger.warning(f"Failed to parse timestamps: {e}, using sequential hours")
            now = datetime.now()
            for i in range(count):
                timestamps.append(now - timedelta(hours=count - 1 - i))

        return timestamps

    def process_all_files(self, days: int) -> pd.DataFrame:
        """
        处理指定天数的所有数据文件

        Args:
            days: 天数

        Returns:
            合并后的DataFrame
        """
        pattern = f"ammo_*_{days}d_*.json"
        files = list(self.hourly_dir.glob(pattern))

        logger.info(f"Found {len(files)} files for {days} days")

        all_dfs = []
        for filepath in files:
            try:
                data = self.load_hourly_file(str(filepath))
                df = self.parse_time_series_from_api(data.get('raw_b', data) if isinstance(data, dict) and 'raw_b' in data else data, days)

                # 从文件名提取item_id和name
                filename = filepath.stem
                parts = filename.split('_')
                if len(parts) >= 3:
                    df['item_id'] = parts[1]
                    df['item_name'] = '_'.join(parts[2:-2])

                all_dfs.append(df)
            except Exception as e:
                logger.error(f"Error processing {filepath}: {e}")

        if all_dfs:
            return pd.concat(all_dfs, ignore_index=True)
        return pd.DataFrame()

    def create_time_series_csv(self, days: int) -> str:
        """
        创建时间序列CSV文件

        Args:
            days: 天数

        Returns:
            输出文件路径
        """
        df = self.process_all_files(days)

        if df.empty:
            logger.warning(f"No data found for {days} days")
            return ""

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = self.daily_dir / f"timeseries_{days}d_{timestamp}.csv"
        df.to_csv(output_path, index=False, encoding='utf-8-sig')

        logger.info(f"Saved time series CSV to {output_path}")
        return str(output_path)

    def build_hourly_series(self, df: pd.DataFrame, item_id: int, freq: str = "1h") -> pd.Series:
        """
        构建等间隔的小时级时间序列

        Args:
            df: 原始数据DataFrame
            item_id: 物品ID
            freq: 频率 (1h=1小时)

        Returns:
            时间序列
        """
        item_df = df[df['item_id'] == item_id].copy()
        item_df['timestamp'] = pd.to_datetime(item_df['timestamp'])
        item_df = item_df.sort_values('timestamp')

        # 设置索引并重采样
        series = item_df.set_index('timestamp')['price']
        series = series.astype(float)

        # 重采样为等间隔
        series = series.resample(freq).last().ffill()

        return series

    def calculate_statistics(self, df: pd.DataFrame) -> Dict:
        """
        计算价格统计信息

        Args:
            df: 价格数据DataFrame

        Returns:
            统计信息字典
        """
        if df.empty or 'price' not in df.columns:
            return {}

        prices = df['price'].dropna()

        return {
            "count": len(prices),
            "mean": float(prices.mean()),
            "std": float(prices.std()),
            "min": float(prices.min()),
            "max": float(prices.max()),
            "median": float(prices.median()),
            "q25": float(prices.quantile(0.25)),
            "q75": float(prices.quantile(0.75)),
        }


def main():
    """测试数据处理"""
    processor = DataProcessor()

    # 处理不同天数的数据
    for days in [1, 7, 30, 60]:
        logger.info(f"Processing {days} day data...")
        processor.create_time_series_csv(days)


if __name__ == "__main__":
    main()
