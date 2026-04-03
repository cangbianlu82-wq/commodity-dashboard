"""
大宗商品数据获取模块
支持：原油、粮食、化肥、贵金属、LME金属等
数据源：Yahoo Finance
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import time
import random

# 商品代码映射（Yahoo Finance期货代码）
COMMODITY_SYMBOLS = {
    # 原油与天然气
    "Brent原油": "BZ=F",
    "WTI原油": "CL=F",
    "天然气": "NG=F",
    "天然气JKM": "JKM=F",  # Japan Korea Marker - 亚洲LNG基准
    "天然气TTF": "TTF=F",  # Dutch TTF - 欧洲天然气基准
    "取暖油": "HO=F",
    "汽油": "RB=F",
    
    # 贵金属
    "黄金": "GC=F",
    "白银": "SI=F",
    "铂金": "PL=F",
    "钯金": "PA=F",
    
    # LME基础金属 (通过ETF或相关期货获取)
    "铜": "HG=F",  # 铜期货
    "锡": "DBB",   # 使用Invesco DB Base Metals Fund作为基础金属综合指标(含锡)
    "锌": "DBB",   # 使用基础金属ETF
    "铝": "DBB",   # 使用基础金属ETF
    "镍": "PICK",  # iShares MSCI Global Metals & Mining Producers ETF
    "铅": "PICK",  # 使用金属矿业ETF
    
    # 粮食
    "玉米": "ZC=F",
    "小麦": "ZW=F",
    "大豆": "ZS=F",
    "大豆油": "ZL=F",
    "豆粕": "ZM=F",
    "糙米": "ZR=F",
    "燕麦": "ZO=F",
    
    # 软商品
    "棉花": "CT=F",
    "咖啡": "KC=F",
    "糖": "SB=F",
    "可可": "CC=F",
    
    # 化肥相关（通过相关股票或指数间接反映）
    "尿素": "NTR",  # Nutrien (化肥公司)
    "CF工业": "CF",  # CF Industries (氮肥公司)
    "Mosaic": "MOS",  # Mosaic (磷肥钾肥)
    "氮肥指数": "NTR",  # 用Nutrien代表
    
    # 美股能源股 - 十大能源公司
    "埃克森美孚": "XOM",           # Exxon Mobil
    "雪佛龙": "CVX",               # Chevron
    "Gulfport Energy": "GPOR",     # Gulfport Energy
    "西方石油": "OXY",             # Occidental Petroleum
    "Coterra Energy": "CTRA",      # Coterra Energy
    "康菲石油": "COP",             # ConocoPhillips
    "Texas Pacific Land": "TPL",   # Texas Pacific Land
    "戴文能源": "DVN",             # Devon Energy
    "Magnolia Oil & Gas": "MGY",   # Magnolia Oil & Gas
    "Viper Energy": "VNOM",        # Viper Energy Partners
}

# 分类分组
CATEGORIES = {
    "能源": ["Brent原油", "WTI原油", "天然气", "天然气JKM", "天然气TTF", "取暖油", "汽油"],
    "贵金属": ["黄金", "白银", "铂金", "钯金"],
    "LME金属": ["铜", "锡", "锌", "铝", "镍", "铅"],
    "粮食": ["玉米", "小麦", "大豆", "大豆油", "豆粕", "糙米", "燕麦"],
    "软商品": ["棉花", "咖啡", "糖", "可可"],
    "化肥相关": ["尿素", "CF工业", "Mosaic"],
    "美股能源": ["埃克森美孚", "雪佛龙", "Gulfport Energy", "西方石油", "Coterra Energy", 
                "康菲石油", "Texas Pacific Land", "戴文能源", "Magnolia Oil & Gas", "Viper Energy"],
}


class CommodityDataFetcher:
    """大宗商品数据获取器"""
    
    @staticmethod
    def get_symbol_from_name(name: str) -> Optional[str]:
        """根据名称获取代码"""
        return COMMODITY_SYMBOLS.get(name)
    
    def __init__(self):
        self.cache = {}
        self.cache_time = None
        self.cache_duration = 120  # 缓存120秒（2分钟）
        self.request_delay = 0.5   # 请求间隔0.5秒
        self.last_request_time = 0
    
    def _rate_limit(self):
        """请求限流，避免触发API限制"""
        current_time = time.time()
        elapsed = current_time - self.last_request_time
        if elapsed < self.request_delay:
            time.sleep(self.request_delay - elapsed)
        self.last_request_time = time.time()
    
    def get_current_price(self, symbol: str, retries: int = 3) -> Optional[Dict]:
        """获取当前价格（带重试机制）"""
        for attempt in range(retries):
            try:
                # 限流
                self._rate_limit()
                
                ticker = yf.Ticker(symbol)
                history = ticker.history(period="5d")
                
                if history.empty:
                    return None
                
                current_price = history['Close'].iloc[-1]
                prev_close = history['Close'].iloc[-2] if len(history) > 1 else current_price
                change = current_price - prev_close
                change_pct = (change / prev_close) * 100 if prev_close != 0 else 0
                
                return {
                    "price": round(current_price, 4),
                    "change": round(change, 4),
                    "change_pct": round(change_pct, 2),
                    "prev_close": round(prev_close, 4),
                    "high": round(history['High'].iloc[-1], 4),
                    "low": round(history['Low'].iloc[-1], 4),
                    "volume": int(history['Volume'].iloc[-1]),
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "currency": "USD",
                }
            except Exception as e:
                error_msg = str(e)
                if "Too Many Requests" in error_msg or "Rate limited" in error_msg:
                    wait_time = (attempt + 1) * 2 + random.uniform(0, 1)
                    print(f"Rate limited for {symbol}, waiting {wait_time:.1f}s...")
                    time.sleep(wait_time)
                    continue
                else:
                    print(f"Error fetching {symbol}: {e}")
                    return None
        
        print(f"Failed to fetch {symbol} after {retries} retries")
        return None
    
    def get_historical_data(self, symbol: str, period: str = "1mo") -> Optional[pd.DataFrame]:
        """获取历史数据"""
        try:
            self._rate_limit()
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=period)
            return hist
        except Exception as e:
            print(f"Error fetching history for {symbol}: {e}")
            return None
    
    def get_category_data(self, category: str) -> Dict[str, Dict]:
        """获取某一分类的所有数据"""
        items = CATEGORIES.get(category, [])
        results = {}
        
        for name in items:
            symbol = COMMODITY_SYMBOLS.get(name)
            if symbol:
                data = self.get_current_price(symbol)
                if data:
                    results[name] = data
        
        return results
    
    def get_all_data(self) -> Dict[str, Dict[str, Dict]]:
        """获取所有分类数据"""
        # 检查缓存
        if self.cache_time and (datetime.now() - self.cache_time).seconds < self.cache_duration:
            return self.cache
        
        all_data = {}
        for category in CATEGORIES.keys():
            all_data[category] = self.get_category_data(category)
        
        self.cache = all_data
        self.cache_time = datetime.now()
        return all_data
    
    def get_price_with_history(self, name: str, history_period: str = "3mo") -> Optional[Dict]:
        """获取价格和历史数据"""
        symbol = COMMODITY_SYMBOLS.get(name)
        if not symbol:
            return None
        
        current = self.get_current_price(symbol)
        history = self.get_historical_data(symbol, history_period)
        
        if current:
            return {
                "current": current,
                "history": history,
                "symbol": symbol,
                "name": name,
            }
        return None


# 模拟LME库存数据（实际生产环境应接入专业API）
def get_lme_inventory_mock() -> pd.DataFrame:
    """获取LME库存数据（模拟数据，实际应接入LME官方API）"""
    # 这是示例数据结构，实际使用时需要接入真实API
    data = {
        "金属": ["铜", "铝", "锌", "铅", "镍", "锡"],
        "库存(吨)": [105000, 450000, 220000, 180000, 52000, 4800],
        "日变化": [-1250, -3200, -850, -400, +120, -25],
        "周变化": [-5500, -12500, -3200, -1800, +450, -150],
    }
    return pd.DataFrame(data)


# 获取汇率数据
def get_usd_cny_rate() -> float:
    """获取美元兑人民币汇率"""
    try:
        fetcher = CommodityDataFetcher()
        data = fetcher.get_current_price("CNY=X")
        if data:
            return round(data['price'], 4)
    except:
        pass
    return 7.25  # 默认值


if __name__ == "__main__":
    # 测试数据获取
    fetcher = CommodityDataFetcher()
    
    print("=== 测试获取原油数据 ===")
    oil_data = fetcher.get_price_with_history("WTI原油")
    if oil_data:
        print(f"WTI原油: ${oil_data['current']['price']}")
        print(f"变化: {oil_data['current']['change_pct']}%")
    
    print("\n=== 测试获取黄金数据 ===")
    gold_data = fetcher.get_price_with_history("黄金")
    if gold_data:
        print(f"黄金: ${gold_data['current']['price']}")
        print(f"变化: {gold_data['current']['change_pct']}%")
    
    print("\n=== 测试获取铜数据 ===")
    copper_data = fetcher.get_price_with_history("铜")
    if copper_data:
        print(f"铜: ${copper_data['current']['price']}")
        print(f"变化: {copper_data['current']['change_pct']}%")
    
    print("\n=== 支持的监控分类 ===")
    for cat, items in CATEGORIES.items():
        print(f'{cat}: {len(items)} 个品种')
