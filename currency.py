"""
多货币支持模块
自动获取汇率，支持多种货币显示
"""

import yfinance as yf
from functools import lru_cache
from typing import Dict
from datetime import datetime, timedelta


class CurrencyConverter:
    """货币转换器"""
    
    # 货币代码映射
    CURRENCIES = {
        'USD': {'symbol': 'USD', 'name': '美元', 'flag': '🇺🇸'},
        'CNY': {'symbol': 'CNY', 'name': '人民币', 'flag': '🇨🇳'},
        'EUR': {'symbol': 'EUR', 'name': '欧元', 'flag': '🇪🇺'},
        'JPY': {'symbol': 'JPY', 'name': '日元', 'flag': '🇯🇵'},
        'GBP': {'symbol': 'GBP', 'name': '英镑', 'flag': '🇬🇧'},
        'AUD': {'symbol': 'AUD', 'name': '澳元', 'flag': '🇦🇺'},
        'CAD': {'symbol': 'CAD', 'name': '加元', 'flag': '🇨🇦'},
        'CHF': {'symbol': 'CHF', 'name': '瑞郎', 'flag': '🇨🇭'},
        'HKD': {'symbol': 'HKD', 'name': '港币', 'flag': '🇭🇰'},
        'SGD': {'symbol': 'SGD', 'name': '新加坡元', 'flag': '🇸🇬'},
    }
    
    def __init__(self):
        self._rates = {}
        self._last_update = None
        self._cache_duration = 300  # 5分钟缓存
    
    def _fetch_rate(self, from_currency: str, to_currency: str) -> float:
        """从Yahoo Finance获取汇率"""
        try:
            if from_currency == to_currency:
                return 1.0
            
            # Yahoo Finance 汇率代码格式: CNY=X (美元对人民币)
            if from_currency == 'USD':
                ticker_symbol = f"{to_currency}=X"
            elif to_currency == 'USD':
                ticker_symbol = f"{from_currency}=X"
                # 需要倒数
                ticker = yf.Ticker(f"{from_currency}=X")
                hist = ticker.history(period="1d")
                if not hist.empty:
                    return 1.0 / hist['Close'].iloc[-1]
                return 1.0
            else:
                # 需要USD中转
                usd_to_from = self._fetch_rate('USD', from_currency)
                usd_to_to = self._fetch_rate('USD', to_currency)
                return usd_to_to / usd_to_from
            
            ticker = yf.Ticker(ticker_symbol)
            hist = ticker.history(period="1d")
            
            if not hist.empty:
                return hist['Close'].iloc[-1]
            return 1.0
            
        except Exception as e:
            print(f"Error fetching rate {from_currency}/{to_currency}: {e}")
            # 返回默认汇率
            defaults = {
                ('USD', 'CNY'): 7.25,
                ('USD', 'EUR'): 0.92,
                ('USD', 'JPY'): 150.0,
                ('USD', 'GBP'): 0.79,
                ('USD', 'AUD'): 1.52,
                ('USD', 'CAD'): 1.35,
                ('USD', 'CHF'): 0.88,
                ('USD', 'HKD'): 7.82,
                ('USD', 'SGD'): 1.34,
            }
            return defaults.get((from_currency, to_currency), 1.0)
    
    def get_rate(self, from_currency: str, to_currency: str) -> float:
        """获取汇率（带缓存）"""
        cache_key = f"{from_currency}_{to_currency}"
        
        # 检查缓存
        if (cache_key in self._rates and 
            self._last_update and 
            (datetime.now() - self._last_update).seconds < self._cache_duration):
            return self._rates[cache_key]
        
        # 获取新汇率
        rate = self._fetch_rate(from_currency, to_currency)
        self._rates[cache_key] = rate
        self._last_update = datetime.now()
        
        return rate
    
    def convert(self, amount: float, from_currency: str, to_currency: str) -> float:
        """转换货币"""
        rate = self.get_rate(from_currency, to_currency)
        return amount * rate
    
    def get_all_rates(self, base_currency: str = 'USD') -> Dict[str, float]:
        """获取所有支持的货币汇率"""
        rates = {}
        for currency in self.CURRENCIES.keys():
            if currency != base_currency:
                rates[currency] = self.get_rate(base_currency, currency)
            else:
                rates[currency] = 1.0
        return rates
    
    def format_price(self, price: float, currency: str, decimals: int = 2) -> str:
        """格式化价格显示"""
        currency_info = self.CURRENCIES.get(currency, {})
        flag = currency_info.get('flag', '')
        
        # 根据价格大小调整小数位
        if price >= 1000:
            formatted = f"{price:,.{decimals}f}"
        elif price >= 1:
            formatted = f"{price:.{decimals}f}"
        else:
            formatted = f"{price:.4f}"
        
        return f"{flag} {formatted}"
    
    def get_currency_info(self, currency: str) -> Dict:
        """获取货币信息"""
        return self.CURRENCIES.get(currency, {'symbol': currency, 'name': currency, 'flag': ''})


# 全局转换器实例
_converter = None

def get_converter() -> CurrencyConverter:
    """获取全局货币转换器实例"""
    global _converter
    if _converter is None:
        _converter = CurrencyConverter()
    return _converter


if __name__ == "__main__":
    # 测试货币转换
    print("=== 货币转换测试 ===\n")
    
    conv = CurrencyConverter()
    
    # 测试USD转其他货币
    usd_amount = 100
    print(f"{usd_amount} USD 换算:")
    
    for currency in ['CNY', 'EUR', 'JPY', 'GBP']:
        rate = conv.get_rate('USD', currency)
        converted = conv.convert(usd_amount, 'USD', currency)
        formatted = conv.format_price(converted, currency)
        print(f"  汇率 {currency}: {rate:.4f} -> {formatted}")
    
    print("\n所有汇率 (以USD为基准):")
    all_rates = conv.get_all_rates('USD')
    for curr, rate in all_rates.items():
        info = conv.get_currency_info(curr)
        print(f"  {info['flag']} {curr}: {rate:.4f}")
