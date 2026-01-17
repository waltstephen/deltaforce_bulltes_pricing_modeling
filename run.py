#!/usr/bin/env python3
"""
主入口文件 - 运行爬虫
"""
import os
import sys

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.scraper import AmmoPriceScraper


def main():
    """主函数"""
    print("=" * 50)
    print("Delta LSTM - 子弹价格数据爬虫")
    print("=" * 50)

    # 检查环境变量
    token = os.environ.get("ORZICE_TOKEN")
    if not token:
        print("\n错误: 请先设置 ORZICE_TOKEN 环境变量")
        print("\n设置方法:")
        print("  Linux/Mac:  export ORZICE_TOKEN='your_token_here'")
        print("  Windows PowerShell:  $env:ORZICE_TOKEN='your_token_here'")
        print("\n获取Token: 访问 https://orzice.com/open 申请白名单")
        return

    print(f"\nToken已设置: {token[:10]}...")
    print("\n开始爬取数据...")

    scraper = AmmoPriceScraper()

    # 爬取所有数据 (1天, 7天, 30天, 60天)
    results = scraper.scrape_all_data(days_list=[1, 7, 30, 60])

    print("\n" + "=" * 50)
    print("爬取完成!")
    print(f"  总物品数: {results['total_items']}")
    print(f"  爬取天数: {results['days_scraped']}")
    print("=" * 50)


if __name__ == "__main__":
    main()
