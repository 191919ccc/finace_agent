"""
cache.py — 本地 JSON 缓存模块
功能：将搜索结果缓存到本地文件，24小时内同一公司不重复调用 API
"""
import os
import json
import time

CACHE_FILE = "finance_cache.json"
CACHE_TTL  = 86400   # 缓存有效期：24小时（单位：秒）


def _load() -> dict:
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save(data: dict):
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get(company_name: str) -> str | None:
    """
    读取缓存。若缓存存在且未过期返回字符串，否则返回 None。
    """
    store = _load()
    key   = company_name.strip()
    entry = store.get(key)
    if not entry:
        return None
    if time.time() - entry["ts"] > CACHE_TTL:
        print(f"  [缓存] {company_name} 的缓存已过期，将重新搜索。")
        return None
    age_h = (time.time() - entry["ts"]) / 3600
    print(f"  [缓存] 命中！{company_name} 的数据来自 {age_h:.1f} 小时前的缓存，跳过联网搜索。")
    return entry["text"]


def set(company_name: str, text: str):
    """
    将搜索结果写入缓存。
    """
    store = _load()
    store[company_name.strip()] = {"ts": time.time(), "text": text}
    _save(store)
    print(f"  [缓存] 已保存 {company_name} 的搜索结果到本地缓存。")


def clear(company_name: str = None):
    """
    清除指定公司缓存；不传参则清空全部。
    """
    if company_name is None:
        _save({})
        print("  [缓存] 已清空所有缓存。")
    else:
        store = _load()
        store.pop(company_name.strip(), None)
        _save(store)
        print(f"  [缓存] 已清除 {company_name} 的缓存。")


def list_all():
    """
    打印当前所有缓存条目及其状态。
    """
    store = _load()
    if not store:
        print("  [缓存] 当前无任何缓存。")
        return
    print(f"\n  {'公司名称':<20} {'缓存时间':<22} {'状态'}")
    print("  " + "-" * 55)
    now = time.time()
    for name, entry in store.items():
        age    = now - entry["ts"]
        status = "有效" if age < CACHE_TTL else "已过期"
        ts_str = time.strftime("%Y-%m-%d %H:%M", time.localtime(entry["ts"]))
        print(f"  {name:<20} {ts_str:<22} {status}")
