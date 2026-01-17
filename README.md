# Delta LSTM - 三角洲行动子弹价格数据爬虫

爬取三角洲行动游戏内子弹价格数据，用于价格预测和分析。

## 项目结构

```
delta_lstm/
├── config/
│   ├── __init__.py
│   └── config.py          # 配置文件
├── src/
│   ├── __init__.py
│   ├── api_client.py      # API客户端
│   ├── data_storage.py    # 数据存储
│   ├── data_processor.py  # 数据处理
│   └── scraper.py         # 主爬虫
├── data/
│   ├── raw/               # 原始数据
│   ├── hourly/            # 小时级数据
│   └── daily/             # 日汇总数据
├── logs/                  # 日志文件
├── requirements.txt       # 依赖包
├── run.py                # 主入口
└── todo.md               # 任务说明
```

## 安装

```bash
pip install -r requirements.txt
```

## 配置

设置API Token (环境变量):

```bash
# Linux/Mac
export ORZICE_TOKEN="your_token_here"

# Windows PowerShell
$env:ORZICE_TOKEN="your_token_here"
```

获取Token: 访问 https://orzice.com/open 申请白名单

## 使用

### 运行完整爬取 (1/7/30/60天数据)

```bash
python run.py
```

### 指定天数爬取

```bash
python src/scraper.py --days 1 7 30
```

### 创建当前价格快照

```bash
python src/scraper.py --snapshot
```

### 爬取单个物品

```bash
python src/scraper.py --single <物品ID>
```

## API接口

| 接口 | 说明 |
|------|------|
| `/item_list` | 获取物品列表 |
| `/minute` | 获取分钟级数据 |
| `/day` | 获取天级数据 |

## 输出格式

- **JSON**: 原始API数据
- **JSONL**: 快照数据 (按日期追加)
- **CSV**: 汇总数据，便于分析
