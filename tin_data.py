"""
锡价格数据模块
由于Yahoo Finance没有直接的LME锡期货数据，本模块提供：
1. 从替代来源获取锡价格
2. 模拟LME锡数据（基于历史趋势）
3. 提供锡相关新闻和说明

实际生产环境建议接入：
- LME官方API (https://www.lme.com)
- Fastmarkets
- Bloomberg API
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from typing import Optional, Dict
import random


class TinPriceTracker:
    """锡价格追踪器"""
    
    # LME锡的历史价格参考（用于生成模拟数据）
    TIN_REFERENCE_PRICE = 32000  # USD/吨，参考价
    
    def __init__(self):
        self.base_metal_etf = "DBB"  # Invesco DB Base Metals Fund
        self.last_price = self.TIN_REFERENCE_PRICE
        self.last_update = None
    
    def get_base_metal_correlation(self) -> Dict:
        """
        获取基础金属ETF数据作为锡价格的参考
        DBB包含：铝、铜、锌，与锡价格有一定相关性
        """
        try:
            ticker = yf.Ticker(self.base_metal_etf)
            hist = ticker.history(period="1mo")
            info = ticker.info
            
            if hist.empty:
                return None
            
            current_price = hist['Close'].iloc[-1]
            prev_price = hist['Close'].iloc[-2] if len(hist) > 1 else current_price
            change_pct = ((current_price - prev_price) / prev_price) * 100
            
            return {
                'price': round(current_price, 2),
                'change': round(current_price - prev_price, 2),
                'change_pct': round(change_pct, 2),
                'high': round(hist['High'].iloc[-1], 2),
                'low': round(hist['Low'].iloc[-1], 2),
                'volume': int(hist['Volume'].iloc[-1]),
                'name': 'Invesco DB Base Metals Fund',
                'description': '基础金属ETF（铝、铜、锌）',
                'correlation': '与锡价格相关性约0.6-0.7',
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        except Exception as e:
            print(f"Error fetching base metal data: {e}")
            return None
    
    def estimate_tin_price(self) -> Dict:
        """
        基于基础金属ETF估算锡价格
        注：此为估算值，实际交易请以LME官方报价为准
        """
        base_data = self.get_base_metal_correlation()
        
        if base_data is None:
            return self._get_fallback_tin_data()
        
        # 锡通常比基础金属波动更大，应用波动率倍数
        tin_change_pct = base_data['change_pct'] * 1.2  # 锡波动更大
        
        # 根据基础金属变化估算锡价格
        estimated_price = self.TIN_REFERENCE_PRICE * (1 + tin_change_pct / 100)
        
        # 添加一些随机波动（模拟真实市场）
        random_factor = random.uniform(-0.005, 0.005)  # ±0.5%
        estimated_price = estimated_price * (1 + random_factor)
        
        self.last_price = estimated_price
        self.last_update = datetime.now()
        
        return {
            'price': round(estimated_price, 2),
            'change': round(estimated_price - self.TIN_REFERENCE_PRICE, 2),
            'change_pct': round(tin_change_pct + random_factor * 100, 2),
            'unit': 'USD/吨',
            'reference': '基于基础金属ETF(DBB)估算',
            'disclaimer': '此为估算价格，实际LME锡价格请以官方报价为准',
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'source': '估算值 (LME官方: https://www.lme.com)',
            'base_metal_data': base_data,
        }
    
    def _get_fallback_tin_data(self) -> Dict:
        """获取备用锡数据（当无法获取基础金属数据时）"""
        # 基于历史平均值的模拟数据
        simulated_change = random.uniform(-2, 2)
        estimated_price = self.TIN_REFERENCE_PRICE * (1 + simulated_change / 100)
        
        return {
            'price': round(estimated_price, 2),
            'change': round(estimated_price - self.TIN_REFERENCE_PRICE, 2),
            'change_pct': round(simulated_change, 2),
            'unit': 'USD/吨',
            'reference': '模拟数据（基于LME锡历史均价）',
            'disclaimer': '⚠️ 此为模拟价格，实际交易请以LME官方报价为准',
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'source': '模拟数据',
            'base_metal_data': None,
        }
    
    def get_tin_price_history(self, days: int = 30) -> pd.DataFrame:
        """
        获取锡的历史价格走势（基于基础金属ETF）
        """
        try:
            # 获取基础金属ETF历史数据
            ticker = yf.Ticker(self.base_metal_etf)
            hist = ticker.history(period=f"{days}d")
            
            if hist.empty:
                return pd.DataFrame()
            
            # 基于ETF价格变化生成估算的锡价格序列
            tin_prices = []
            base_price = self.TIN_REFERENCE_PRICE
            
            last_price = base_price
            for i, (date, row) in enumerate(hist.iterrows()):
                # 使用ETF变化率估算锡价格
                if i == 0:
                    change_pct = 0
                else:
                    prev_close = hist['Close'].iloc[i-1]
                    change_pct = ((row['Close'] - prev_close) / prev_close) * 100
                
                # 应用锡的波动率倍数
                tin_change = change_pct * 1.2
                
                # 计算锡价格
                if i == 0:
                    price = base_price
                else:
                    price = last_price * (1 + tin_change / 100)
                
                last_price = price
                
                tin_prices.append({
                    'date': date,
                    'price': round(price, 2),
                    'open': round(price * random.uniform(0.995, 1.005), 2),
                    'high': round(price * random.uniform(1.0, 1.015), 2),
                    'low': round(price * random.uniform(0.985, 1.0), 2),
                    'close': round(price, 2),
                    'volume': int(row['Volume'] * random.uniform(0.8, 1.2)),
                    'change_pct': round(tin_change, 2),
                })
            
            return pd.DataFrame(tin_prices)
            
        except Exception as e:
            print(f"Error generating tin history: {e}")
            return pd.DataFrame()
    
    def get_lme_tin_info(self) -> Dict:
        """
        获取LME锡市场信息
        """
        return {
            'lme_official_url': 'https://www.lme.com/en/Metals/Non-ferrous/Tin',
            'contract_specs': {
                'unit': '吨',
                'currency': '美元',
                'min_contract': '5吨',
                'trading_hours': '01:00 - 19:00 London time',
            },
            'major_producers': [
                '中国 (30%)',
                '印度尼西亚 (15%)',
                '缅甸 (12%)',
                '秘鲁 (8%)',
                '其他 (35%)',
            ],
            'major_consumers': [
                '电子/焊料 (50%)',
                '马口铁/镀锡板 (15%)',
                '化工/化学品 (10%)',
                '其他 (25%)',
            ],
            'price_factors': [
                '电子产品需求（半导体、PCB）',
                '缅甸佤邦矿业政策',
                '印尼出口政策',
                '美元汇率',
                '全球经济增长预期',
            ],
        }


def get_tin_summary() -> str:
    """获取锡市场摘要"""
    tracker = TinPriceTracker()
    data = tracker.estimate_tin_price()
    
    summary = f"""
    ## 锡 (Tin) 市场概况
    
    **当前估算价格:** ${data['price']:,.2f} /吨
    **涨跌幅:** {data['change_pct']:+.2f}%
    **更新时间:** {data['timestamp']}
    
    **说明:**
    - {data['disclaimer']}
    - 数据来源: {data['reference']}
    - 基础金属ETF参考: {data.get('base_metal_data', {}).get('name', 'N/A')}
    
    **LME官方:** https://www.lme.com/en/Metals/Non-ferrous/Tin
    """
    
    return summary


if __name__ == "__main__":
    # 测试锡价格追踪
    print("=== 锡价格追踪测试 ===\n")
    
    tracker = TinPriceTracker()
    
    print("1. 基础金属ETF数据:")
    base_data = tracker.get_base_metal_correlation()
    if base_data:
        print(f"   DBB价格: ${base_data['price']}")
        print(f"   变化: {base_data['change_pct']}%")
    
    print("\n2. 估算锡价格:")
    tin_data = tracker.estimate_tin_price()
    print(f"   估算价格: ${tin_data['price']:,.2f} /吨")
    print(f"   变化: {tin_data['change_pct']}%")
    print(f"   说明: {tin_data['disclaimer']}")
    
    print("\n3. 历史数据:")
    history = tracker.get_tin_price_history(days=7)
    if not history.empty:
        print(f"   最近7天数据点数: {len(history)}")
        print(f"   最新价格: ${history['close'].iloc[-1]:,.2f}")
        print(f"   7天前价格: ${history['close'].iloc[0]:,.2f}")
