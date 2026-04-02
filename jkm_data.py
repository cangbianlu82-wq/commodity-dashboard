"""
天然气 JKM (Japan Korea Marker) 数据模块
JKM 是亚洲 LNG 市场的基准价格指标
"""

import yfinance as yf
import pandas as pd
from datetime import datetime
from typing import Dict, Optional


class JKMTracker:
    """JKM 天然气价格追踪器"""
    
    # 相关合约代码
    SYMBOLS = {
        'JKM': 'JKM=F',      # Japan Korea Marker 期货
        'NG': 'NG=F',        # 美国亨利港天然气 (对比)
        'TTF': 'TTF=F',      # 欧洲荷兰TTF天然气 (对比)
    }
    
    def __init__(self):
        pass
    
    def get_jkm_data(self) -> Optional[Dict]:
        """获取 JKM 天然气数据"""
        try:
            ticker = yf.Ticker(self.SYMBOLS['JKM'])
            hist = ticker.history(period="5d")
            info = ticker.info
            
            if hist.empty:
                return None
            
            current_price = hist['Close'].iloc[-1]
            prev_close = hist['Close'].iloc[-2] if len(hist) > 1 else current_price
            change = current_price - prev_close
            change_pct = (change / prev_close) * 100 if prev_close != 0 else 0
            
            return {
                'price': round(current_price, 3),
                'change': round(change, 3),
                'change_pct': round(change_pct, 2),
                'high': round(hist['High'].iloc[-1], 3),
                'low': round(hist['Low'].iloc[-1], 3),
                'volume': int(hist['Volume'].iloc[-1]),
                'prev_close': round(prev_close, 3),
                'name': 'JKM LNG 期货',
                'description': 'Japan Korea Marker - 亚洲LNG基准价格',
                'unit': 'USD/MMBtu',
                'exchange': 'CME',
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'yahoo_url': f"https://finance.yahoo.com/quote/{self.SYMBOLS['JKM']}",
            }
        except Exception as e:
            print(f"Error fetching JKM data: {e}")
            return None
    
    def get_comparison_data(self) -> Dict[str, Dict]:
        """获取全球主要天然气价格对比"""
        results = {}
        
        for name, symbol in self.SYMBOLS.items():
            try:
                ticker = yf.Ticker(symbol)
                hist = ticker.history(period="5d")
                
                if not hist.empty:
                    current = hist['Close'].iloc[-1]
                    prev = hist['Close'].iloc[-2] if len(hist) > 1 else current
                    change_pct = ((current - prev) / prev) * 100 if prev != 0 else 0
                    
                    # 统一转换为 USD/MMBtu 单位
                    unit = 'USD/MMBtu'
                    price_normalized = current
                    
                    # TTF 通常以欧元/MWh 报价，需要转换（简化处理）
                    if name == 'TTF':
                        unit = 'EUR/MWh (约)'
                    
                    results[name] = {
                        'price': round(current, 3),
                        'change_pct': round(change_pct, 2),
                        'unit': unit,
                        'high': round(hist['High'].iloc[-1], 3),
                        'low': round(hist['Low'].iloc[-1], 3),
                        'name': name,
                        'symbol': symbol,
                    }
            except Exception as e:
                print(f"Error fetching {name}: {e}")
        
        return results
    
    def get_price_history(self, symbol: str = 'JKM=F', days: int = 30) -> pd.DataFrame:
        """获取历史价格数据"""
        try:
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period=f"{days}d")
            
            if not hist.empty:
                df = pd.DataFrame({
                    'date': hist.index,
                    'open': hist['Open'],
                    'high': hist['High'],
                    'low': hist['Low'],
                    'close': hist['Close'],
                    'volume': hist['Volume'],
                })
                return df
            
            return pd.DataFrame()
        except Exception as e:
            print(f"Error fetching history for {symbol}: {e}")
            return pd.DataFrame()
    
    def get_all_gas_comparison_history(self, days: int = 30) -> pd.DataFrame:
        """获取全球天然气对比历史数据"""
        comparison_data = {}
        
        for name, symbol in self.SYMBOLS.items():
            try:
                df = self.get_price_history(symbol, days)
                if not df.empty:
                    comparison_data[name] = df[['date', 'close']].rename(columns={'close': name})
            except:
                pass
        
        # 合并所有数据
        if comparison_data:
            result = None
            for name, df in comparison_data.items():
                if result is None:
                    result = df
                else:
                    result = result.merge(df, on='date', how='outer')
            
            return result.sort_values('date')
        
        return pd.DataFrame()
    
    def get_market_info(self) -> Dict:
        """获取 JKM 市场信息"""
        return {
            'name': 'Japan Korea Marker (JKM)',
            'description': '亚洲 LNG 现货市场基准价格',
            'unit': 'USD/MMBtu',
            'trading_hours': 'CME Globex 周日-周五 18:00-17:00 ET',
            'contract_size': '100 MMBtu',
            'settlement': '现金结算',
            'major_buyers': [
                '日本电力公司',
                '韩国天然气公司 (KOGAS)',
                '中国进口商',
                '台湾中油',
            ],
            'price_factors': [
                '北亚冬季气温（供暖需求）',
                '中国LNG进口政策',
                '日本核电重启情况',
                '韩国库存水平',
                '全球LNG船运运力',
                '油价联动（部分长协挂钩油价）',
            ],
            'related_indices': [
                'HH (Henry Hub) - 美国天然气',
                'TTF (Title Transfer Facility) - 欧洲天然气',
                'NBP (National Balancing Point) - 英国天然气',
            ],
            'official_sources': [
                {'name': 'CME Group', 'url': 'https://www.cmegroup.com/markets/energy/natural-gas/japan-korea-marker.html'},
                {'name': 'Platts JKM', 'url': 'https://www.spglobal.com/commodityinsights/'},
                {'name': 'ICE JKM', 'url': 'https://www.theice.com/products/59867269/Japan-Korea-Marker-LNG-Futures'},
            ]
        }


def get_gas_summary() -> str:
    """获取天然气市场摘要"""
    tracker = JKMTracker()
    jkm_data = tracker.get_jkm_data()
    comparison = tracker.get_comparison_data()
    
    if jkm_data:
        summary = f"""
        ## 天然气 JKM 市场概况
        
        **当前价格:** ${jkm_data['price']:.3f} USD/MMBtu
        **涨跌幅:** {jkm_data['change_pct']:+.2f}%
        **日内最高:** ${jkm_data['high']:.3f}
        **日内最低:** ${jkm_data['low']:.3f}
        
        **说明:**
        - JKM (Japan Korea Marker) 是亚洲 LNG 现货市场基准价格
        - 主要反映日本、韩国、中国等北亚国家的 LNG 进口价格
        - 合约单位: USD/MMBtu (美元/百万英热单位)
        
        **Yahoo Finance:** {jkm_data['yahoo_url']}
        """
        return summary
    
    return "无法获取 JKM 数据"


if __name__ == "__main__":
    # 测试 JKM 追踪
    print("=== JKM 天然气价格追踪测试 ===\n")
    
    tracker = JKMTracker()
    
    # 测试 JKM 数据
    print("1. JKM 当前数据:")
    jkm_data = tracker.get_jkm_data()
    if jkm_data:
        print(f"   价格: ${jkm_data['price']:.3f} USD/MMBtu")
        print(f"   变化: {jkm_data['change_pct']:+.2f}%")
        print(f"   最高: ${jkm_data['high']:.3f}")
        print(f"   最低: ${jkm_data['low']:.3f}")
    
    # 测试对比数据
    print("\n2. 全球天然气价格对比:")
    comparison = tracker.get_comparison_data()
    for name, data in comparison.items():
        print(f"   {name}: ${data['price']:.3f} ({data['change_pct']:+.2f}%) {data['unit']}")
    
    # 测试历史数据
    print("\n3. JKM 历史数据 (7天):")
    history = tracker.get_price_history(days=7)
    if not history.empty:
        print(f"   数据点数: {len(history)}")
        print(f"   最新: ${history['close'].iloc[-1]:.3f}")
        print(f"   7天前: ${history['close'].iloc[0]:.3f}")
