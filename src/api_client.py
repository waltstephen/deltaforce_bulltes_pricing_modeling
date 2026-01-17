"""
API客户端 - 与三角洲数据帝API交互
"""
import os
import time
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from config.config import BASE_URL, TOKEN, LOG_DIR

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / "api_client.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


class OrziceAPIClient:
    """三角洲数据帝API客户端"""

    def __init__(self, token: Optional[str] = None, base_url: str = BASE_URL):
        self.base_url = base_url.rstrip('/')
        self.token = token or TOKEN
        if not self.token:
            raise ValueError("Token is required. Set ORZICE_TOKEN environment variable.")

        # 配置session和重试策略
        self.session = requests.Session()
        retry_strategy = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)

        self.session.headers.update({
            "User-Agent": "delta-ammo-collector/1.0",
            "Accept": "application/json"
        })

    def _request(self, endpoint: str, params: Dict[str, Any]) -> Dict:
        """发送请求"""
        url = f"{self.base_url}/{endpoint}"
        params['token'] = self.token

        try:
            response = self.session.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            if data.get('code') != 0:
                logger.error(f"API error: {data}")
                raise RuntimeError(f"API returned error code {data.get('code')}: {data.get('msg')}")

            return data
        except requests.RequestException as e:
            logger.error(f"Request error: {e}")
            raise

    def get_item_list(
        self,
        types: str = "ammo",
        page: int = 1,
        limit: int = 200,
        lx: str = "list"
    ) -> Dict:
        """
        获取物品列表

        Args:
            types: 物品类型 (ammo=子弹)
            page: 页码
            limit: 每页数量
            lx: 类型 (list=列表)

        Returns:
            包含 count 和 data 的字典
        """
        params = {
            "lx": lx,
            "p": page,
            "limit": limit,
            "types": types
        }
        return self._request("item_list", params)

    def get_all_ammo_items(self, limit: int = 200) -> List[Dict]:
        """
        获取所有子弹物品

        Args:
            limit: 每页数量

        Returns:
            所有子弹物品列表
        """
        logger.info("Fetching all ammo items...")

        # 第一次请求获取总数
        first_page = self.get_item_list(types="ammo", page=1, limit=limit)
        total = int(first_page.get("count", 0))
        items = list(first_page.get("data", []))

        # 计算页数
        pages = max(1, (total + limit - 1) // limit)
        logger.info(f"Total ammo items: {total}, pages: {pages}")

        # 获取剩余页面
        for page in range(2, pages + 1):
            logger.info(f"Fetching page {page}/{pages}...")
            data = self.get_item_list(types="ammo", page=page, limit=limit)
            items.extend(data.get("data", []))
            time.sleep(0.5)  # 避免请求过快

        logger.info(f"Successfully fetched {len(items)} ammo items")
        return items

    def get_minute_data(self, item_id: int, is_zb: int = 0) -> Dict:
        """
        获取分钟级价格数据

        Args:
            item_id: 物品ID
            is_zb: 是否战备 (0=否, 1=是)

        Returns:
            包含 a(时间), b(价格), zb(战备价格) 的字典
        """
        params = {
            "id": item_id,
            "isZb": is_zb
        }
        return self._request("minute", params)

    def get_day_data(self, item_id: int, is_zb: int = 0) -> Dict:
        """
        获取天级价格数据

        Args:
            item_id: 物品ID
            is_zb: 是否战备 (0=否, 1=是)

        Returns:
            包含 a(日期), b(价格), max, min, maxD, minD 的字典
        """
        params = {
            "id": item_id,
            "isZb": is_zb
        }
        return self._request("day", params)


if __name__ == "__main__":
    # 测试代码
    client = OrziceAPIClient()

    # 测试获取子弹列表
    items = client.get_all_ammo_items()
    print(f"Found {len(items)} ammo items")

    # 打印前5个
    for item in items[:5]:
        print(f"  {item.get('id')}: {item.get('name')} - {item.get('price')}")
