"""
主爬虫程序 - 爬取子弹价格数据
"""
import logging
import time
from datetime import datetime
from typing import List, Dict, Optional

from src.api_client import OrziceAPIClient
from src.data_storage import DataStorage
from config.config import DAYS_CONFIG

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class AmmoPriceScraper:
    """子弹价格爬虫"""

    def __init__(self, token: Optional[str] = None):
        self.api = OrziceAPIClient(token)
        self.storage = DataStorage()

    def scrape_all_data(self, days_list: List[int] = None) -> Dict:
        """
        爬取所有子弹的价格数据

        Args:
            days_list: 要爬取的天数列表 [1, 7, 30, 60]

        Returns:
            爬取结果摘要
        """
        if days_list is None:
            days_list = DAYS_CONFIG

        logger.info(f"Starting scrape for days: {days_list}")

        # 1. 获取所有子弹物品
        logger.info("Step 1: Fetching all ammo items...")
        ammo_items = self.api.get_all_ammo_items()

        # 保存物品列表
        self.storage.save_ammo_list(ammo_items, "ammo_list_latest.json")

        results = {
            "total_items": len(ammo_items),
            "days_scraped": days_list,
            "items_data": []
        }

        # 2. 对每个物品爬取价格数据
        logger.info(f"Step 2: Scraping price data for {len(ammo_items)} items...")

        for idx, item in enumerate(ammo_items):
            item_id = item.get('id')
            item_name = item.get('name', 'unknown')
            current_price = item.get('price')

            logger.info(f"[{idx+1}/{len(ammo_items)}] Processing: {item_name} (ID: {item_id})")

            item_result = {
                "item_id": item_id,
                "name": item_name,
                "current_price": current_price,
                "fetch_time": datetime.now().isoformat(),
                "days_data": {}
            }

            # 对每个天数配置爬取数据
            for days in days_list:
                logger.info(f"  Fetching {days} day data...")
                try:
                    # 使用/day接口获取历史数据
                    day_data = self.api.get_day_data(item_id, is_zb=0)

                    # 保存原始数据
                    self.storage.save_hourly_data(item_id, item_name, day_data, days)

                    # 提取关键信息
                    item_result["days_data"][days] = {
                        "max": day_data.get('max'),
                        "min": day_data.get('min'),
                        "maxD": day_data.get('maxD'),
                        "minD": day_data.get('minD'),
                        "data_points": len(day_data.get('b', []))
                    }

                except Exception as e:
                    logger.error(f"  Error fetching {days}d data for {item_name}: {e}")
                    item_result["days_data"][days] = {"error": str(e)}

                time.sleep(0.3)  # 避免请求过快

            results["items_data"].append(item_result)

        # 3. 生成CSV汇总
        logger.info("Step 3: Generating CSV summaries...")
        for days in days_list:
            summary_data = []
            for item_data in results["items_data"]:
                days_info = item_data["days_data"].get(days, {})
                summary_data.append({
                    "item_id": item_data["item_id"],
                    "name": item_data["name"],
                    "current_price": item_data["current_price"],
                    "max_price": days_info.get("max"),
                    "min_price": days_info.get("min"),
                    "maxD": days_info.get("maxD"),
                    "minD": days_info.get("minD"),
                    "data_points": days_info.get("data_points", 0),
                    "fetch_time": item_data["fetch_time"]
                })
            self.storage.save_all_to_csv(summary_data, days)

        logger.info("Scrape completed!")
        return results

    def scrape_single_item(self, item_id: int, item_name: str, days: int = 30) -> Dict:
        """
        爬取单个物品的数据

        Args:
            item_id: 物品ID
            item_name: 物品名称
            days: 天数

        Returns:
            物品数据
        """
        logger.info(f"Fetching data for {item_name} (ID: {item_id}), {days} days")

        day_data = self.api.get_day_data(item_id, is_zb=0)
        self.storage.save_hourly_data(item_id, item_name, day_data, days)

        return {
            "item_id": item_id,
            "name": item_name,
            "days": days,
            "data": day_data
        }

    def create_snapshot(self) -> List[Dict]:
        """
        创建当前时刻的快照

        Returns:
            快照记录列表
        """
        logger.info("Creating price snapshot...")
        items = self.api.get_all_ammo_items()

        timestamp = datetime.now().isoformat()
        records = []

        for item in items:
            records.append({
                "ts": timestamp,
                "item_id": item.get('id'),
                "name": item.get('name'),
                "price": item.get('price'),
                "zb_price": item.get('zb_price'),
                "primaryClass": item.get('primaryClass'),
                "secondClass": item.get('secondClass'),
                "grade": item.get('grade'),
                "day_3_price": item.get('day_3_price'),
                "day_7_price": item.get('day_7_price'),
            })

        self.storage.save_raw_snapshot(records)
        logger.info(f"Snapshot saved with {len(records)} records")
        return records


def main():
    """主函数"""
    import argparse

    parser = argparse.ArgumentParser(description="子弹价格数据爬虫")
    parser.add_argument("--days", nargs="+", type=int, default=[1, 7, 30, 60],
                        help="要爬取的天数 (默认: 1 7 30 60)")
    parser.add_argument("--snapshot", action="store_true",
                        help="只创建快照")
    parser.add_argument("--single", type=int, metavar="ID",
                        help="爬取单个物品ID的数据")

    args = parser.parse_args()

    scraper = AmmoPriceScraper()

    if args.snapshot:
        scraper.create_snapshot()
    elif args.single:
        # 爬取单个物品
        items = scraper.api.get_all_ammo_items()
        target = next((i for i in items if i.get('id') == args.single), None)
        if target:
            scraper.scrape_single_item(args.single, target.get('name', 'unknown'), 30)
        else:
            logger.error(f"Item with ID {args.single} not found")
    else:
        scraper.scrape_all_data(args.days)


if __name__ == "__main__":
    main()
