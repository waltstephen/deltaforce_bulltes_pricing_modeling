可以，而且用时间序列模型做“子弹价格走势/低价窗口”预测是很典型的量化思路：先稳定拿到连续、等间隔的数据，再做基线模型→回测→迭代。下面我按你要的“从 Apifox 获取接口数据→落盘成 JSON/表格→Python 做简单时序建模”给一份可直接开干的 TODO（默认你已经在白名单里拿到 token；平台文档也写了现在是白名单制）。

0）准备（一次性）

 建个项目目录，比如 delta-ammo-ts/

 建 Python 环境：python>=3.10，装包：pip install requests pandas statsmodels pyarrow openpyxl

 把 token 放到环境变量（避免写进代码/仓库）

mac/linux：export ORZICE_TOKEN="xxxx"

windows pwsh：setx ORZICE_TOKEN "xxxx"

1）先用 Apifox 把接口跑通（验证参数/返回结构）

你这站点的开放平台文档在 Apifox 上（work-api.apifox.cn），每个接口页都有 “Run in Apifox”。

在 Apifox 里做这几件事：

 1.1 打开接口页 → 点 Run in Apifox，导入到你的 Apifox（相当于拿到一套 collection）

 1.2 配环境（Environment）

新建环境 orzice

变量：

base_url = https://orzice.com/workApi/v1/sjz_api

token = 你的token

 1.3 先跑“全物品列表/分页”接口（用来拿 ammo 列表 + id）

endpoint：GET /item_list

示例里是：lx=list&p=1&limit=10&types=acc&top=...&token=，你把 types 改成 ammo（站点里子弹分类就是 ammo）

返回里你重点确认这些字段：id（三代 id）、name、price、以及可能的 zb_price 等。

 1.4 再跑“分钟曲线”接口（确认你要不要用它）

endpoint：GET /minute?id&isZb=0&token=，会返回 a(时间刻度字符串) + b(价格序列) + zb(战备相关序列)

文档写了最多 1440 条（24h，每分钟/每10分钟更新）。

 1.5 跑“天曲线”接口（拿 7/30/45 天 + 每天 max/min 等）

endpoint：GET /day?id&isZb=0&token=

返回包含 a(日期)、b(价格)、max/min 以及各自发生时间 maxD/minD（这对找“低价窗口”很有用）。

小建议：真正做长期预测/回测时，不要依赖 minute/day 返回的字符串时间去拼年月日（容易跨月歧义）。更稳的是你自己定时抓“当前快照”，用你本地时间戳作为索引（下面的采集方案就是这么做的）。

2）数据采集策略（强烈推荐：快照法，而不是反复拉 minute）

你最终要的是“可持续、可回测”的历史数据。最佳性价比做法：

每隔固定间隔（比如 1min/5min）调用一次 item_list?types=ammo，把这一刻所有 ammo 的 id,name,price,zb_price,... 记一行快照。
这样你得到的是标准的 panel 数据：(ts, item_id) -> price，建模/回测都舒服。

item_list 的返回结构里有 count 和 data[]，每个 item 里有 id/name/price/zb_price/day_3_price... 等字段，非常适合直接落库。

3）落盘格式（JSONL + 每日导出表格）

建议同时存两份：

原始快照 JSONL（append-only，最稳）

派生表格（CSV/Excel/Parquet，给你分析/画图/回测）

JSONL 一行建议长这样（示意）：

{"ts":"2026-01-17T10:05:00+09:00","item_id":123,"name":"xxx子弹","price":20640,"zb_price":22378,"extra":{"day_3_price":...}}

4）Python 采集脚本（可直接改 token/间隔就跑）

下面是一个“能跑起来”的骨架：分页拉完所有 ammo → 写入 JSONL → 顺手也写一份当日 CSV（你要 Excel 也可以）。

# collector.py
import os, json, time
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
import pandas as pd

BASE_URL = "https://orzice.com/workApi/v1/sjz_api"
TZ = ZoneInfo("Asia/Tokyo")
TOKEN = os.environ["ORZICE_TOKEN"]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "delta-ammo-ts/0.1"})

def fetch_item_list(types="ammo", page=1, limit=200, lx="list"):
    url = f"{BASE_URL}/item_list"
    params = {
        "lx": lx,
        "p": page,
        "limit": limit,
        "types": types,
        "token": TOKEN,
    }
    r = SESSION.get(url, params=params, timeout=20)
    r.raise_for_status()
    j = r.json()
    if j.get("code") != 0:
        raise RuntimeError(f"API error: {j}")
    return j  # includes count + data[]

def snapshot_all_ammo(limit=200):
    # 第一次请求拿 count 决定页数
    first = fetch_item_list(page=1, limit=limit)
    total = int(first.get("count", 0))
    rows = list(first.get("data", []))

    pages = max(1, (total + limit - 1) // limit)
    for p in range(2, pages + 1):
        j = fetch_item_list(page=p, limit=limit)
        rows.extend(j.get("data", []))

    ts = datetime.now(TZ).isoformat()
    out = []
    for it in rows:
        out.append({
            "ts": ts,
            "item_id": it.get("id"),
            "name": it.get("name"),
            "price": it.get("price"),
            "zb_price": it.get("zb_price"),
            "primaryClass": it.get("primaryClass"),
            "secondClass": it.get("secondClass"),
            "grade": it.get("grade"),
            "raw": it,  # 想瘦身就删掉
        })
    return out

def append_jsonl(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

def main(interval_sec=60):
    while True:
        try:
            recs = snapshot_all_ammo()
            day = datetime.now(TZ).strftime("%Y-%m-%d")
            jsonl_path = f"data/raw/ammo_snapshots_{day}.jsonl"
            append_jsonl(jsonl_path, recs)

            # 同步导出一个轻量 CSV（当天）
            df = pd.DataFrame([{
                "ts": r["ts"],
                "item_id": r["item_id"],
                "name": r["name"],
                "price": r["price"],
                "zb_price": r["zb_price"],
            } for r in recs])
            csv_path = f"data/derived/ammo_snapshots_{day}.csv"
            os.makedirs(os.path.dirname(csv_path), exist_ok=True)
            # 追加写：没有 header 就写 header
            write_header = not os.path.exists(csv_path)
            df.to_csv(csv_path, mode="a", index=False, header=write_header, encoding="utf-8-sig")

            print(f"[OK] {recs[0]['ts']}  items={len(recs)}")
        except Exception as e:
            print(f"[ERR] {e}")

        time.sleep(interval_sec)

if __name__ == "__main__":
    main(interval_sec=60)


说明（对应文档）：

这里用的是 item_list，返回里包含 count 和 data[] 的 item 字段（id/name/price/zb_price...）

types=ammo 这个用法来自接口的分类说明（和示例里 types=acc 同一位置替换即可）

5）把快照变成单个子弹的等间隔序列（用于建模）

你做简单时序预测，建议先挑 5~20 个“你真准备倒”的子弹（流动性高、波动大、价差够），再对每个 item 做 univariate。

# make_series.py
import pandas as pd

def load_day_csv(path):
    df = pd.read_csv(path)
    df["ts"] = pd.to_datetime(df["ts"])
    return df

def build_series(df, item_id, freq="5min"):
    s = (df[df["item_id"] == item_id]
         .sort_values("ts")
         .set_index("ts")["price"]
         .astype("float"))
    # 变成等间隔：用 last 作为该桶价格（你也可以用 mean）
    s = s.resample(freq).last().ffill()
    return s

6）最小可用的时间序列建模（两条线：基线 + ARIMA/ETS）

先别急着上复杂模型，按“能回测赚到钱”的标准来：

6.1 基线模型（必须做）

 Naive：预测下一步 = 当前值

 Moving Average：滚动均值

 Exponential Smoothing（ETS）：对短期趋势很友好

6.2 ARIMA（或 SARIMAX）

对价格这种序列，常用做法是对 log(price) 或 diff(log(price)) 建模。

# model_forecast.py
import numpy as np
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX

def forecast_ets(series, horizon=12):  # 例如 5min freq，horizon=12 => 1小时
    y = series.astype(float)
    model = ExponentialSmoothing(y, trend="add", seasonal=None)  # 简单起步
    fit = model.fit(optimized=True)
    return fit.forecast(horizon)

def forecast_arima(series, horizon=12):
    y = np.log(series.astype(float).clip(lower=1))
    model = SARIMAX(y, order=(1,1,1), enforce_stationarity=False, enforce_invertibility=False)
    fit = model.fit(disp=False)
    pred_log = fit.forecast(horizon)
    return np.exp(pred_log)

7）回测与评价（决定“能不能倒”靠这个）

 做 walk-forward（滚动窗口）：例如用过去 7 天训练，预测未来 1 小时 / 1 天

 指标别只看 MAE/MAPE，更关键是“交易相关指标”：

预测“未来 H 内是否会低于某个买入阈值/分位数”（分类/概率）

命中率（precision）、平均买入价相对当日 min 的差距

你假设的手续费/挂单限制下的净收益

另外你可以利用 day 接口返回的 min/minD/max/maxD 来做“低价时间分布”统计：比如某子弹过去 30 天最低价更常出现在每天的哪个时段，这比纯点预测更接近“倒卖策略”。

8）迭代方向（你有 ML 背景的话）

当 ETS/ARIMA 基线跑通后，再上更贴近交易的建模：

 目标从“预测价格”改成“预测未来 H 内的最低价/最大跌幅/是否触发买点”

 特征：lag returns、rolling mean/volatility、time-of-day、day-of-week、（如果你能拿到）版本更新/活动哑变量

 模型：LightGBM/CatBoost 做回归或二分类（对这种噪声市场通常比硬 ARIMA 更好用）

9）你现在就能立刻做的三步（最快闭环）

1）Apifox 跑通 item_list?types=ammo，确认返回里 id/name/price/zb_price 字段与你预期一致。
2）把上面的 collector.py 跑起来，先采 24 小时（1min 或 5min 频率）。
3）挑 5 个子弹，做 ETS 基线回测，看“能不能稳定捕捉低价窗口”，再决定要不要加复杂模型。

如果你把你关心的子弹 item_id（3~10 个）和你打算的采样间隔（1min/5min/10min）告诉我，我可以把“回测脚本 + 交易触发规则（例如分位数买点/止损止盈）”也给你拼成一个端到端可运行的小工程结构。