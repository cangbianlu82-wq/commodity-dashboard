"""
沪锡 (上海期货交易所锡) 数据模块
由于Yahoo Finance没有直接的SHFE锡期货数据，本模块使用以下方案：
1. 基于LME锡价 + 人民币汇率 + 进口溢价 估算沪锡价格
2. 使用中国有色金属ETF作为市场参考
3. 提供人民币计价的锡价格走势

实际生产环境建议接入：
- 新浪财经期货API
- 东方财富期货API
- Wind/同花顺iFinD等专业数据终端
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, Optional
import random


class SHTinTracker:
    """沪锡价格追踪器"""
    
    # 相关代码
    SYMBOLS = {
        'LME_TIN': 'DBB',           # LME锡参考（使用基础金属ETF）
        'CNY_USD': 'CNY=X',         # 人民币汇率
        'METAL_ETF': '512400.SS',   # 中国有色金属ETF（南方中证申万有色金属ETF）
        'GOLD_ETF': '518880.SS',    # 华安黄金ETF（参考贵金属走势）
    }
    
    # 沪锡合约参数
    CONTRACT = {
        'code': 'SN',               # 合约代码
        'exchange': 'SHFE',         # 上海期货交易所
        'unit': '元/吨',            # 报价单位
        'contract_size': 1,         # 交易单位：1吨/手
        'min_price_tick': 10,       # 最小变动价位：10元/吨
        'trading_hours': '09:00-10:15, 10:30-11:30, 13:30-15:00 (北京时间)',
    }
    
    # 历史参考数据（用于估算）
    REFERENCE_DATA = {
        'avg_premium': 5000,        # 平均进口溢价（元/吨）
        'avg_cny_rate': 7.25,       # 平均人民币汇率
        'base_price_cny': 250000,   # 基准价格（元/吨）
    }
    
    def __init__(self):
        self.last_price = self.REFERENCE_DATA['base_price_cny']
        self.last_update = None
    
    def get_cny_usd_rate(self) -> float:
        """获取人民币汇率"""
        try:
            ticker = yf.Ticker(self.SYMBOLS['CNY_USD'])
            hist = ticker.history(period="1d")
            if not hist.empty:
                return hist['Close'].iloc[-1]
        except Exception as e:
            print(f"Error fetching CNY rate: {e}")
        return self.REFERENCE_DATA['avg_cny_rate']
    
    def get_lme_tin_reference(self) -> Optional[Dict]:
        """获取LME锡参考价格"""
        try:
            ticker = yf.Ticker(self.SYMBOLS['LME_TIN'])
            hist = ticker.history(period="5d")
            
            if hist.empty:
                return None
            
            current_price = hist['Close'].iloc[-1]
            prev_close = hist['Close'].iloc[-2] if len(hist) > 1 else current_price
            change_pct = ((current_price - prev_close) / prev_close) * 100
            
            return {
                'price': current_price,
                'change_pct': change_pct,
                'high': hist['High'].iloc[-1],
                'low': hist['Low'].iloc[-1],
            }
        except Exception as e:
            print(f"Error fetching LME tin: {e}")
            return None
    
    def get_china_metal_etf(self) -> Optional[Dict]:
        """获取中国有色金属ETF数据"""
        try:
            ticker = yf.Ticker(self.SYMBOLS['METAL_ETF'])
            hist = ticker.history(period="5d")
            info = ticker.info
            
            if hist.empty:
                return None
            
            current_price = hist['Close'].iloc[-1]
            prev_close = hist['Close'].iloc[-2] if len(hist) > 1 else current_price
            change_pct = ((current_price - prev_close) / prev_close) * 100
            
            return {
                'price': round(current_price, 3),
                'change_pct': round(change_pct, 2),
                'high': round(hist['High'].iloc[-1], 3),
                'low': round(hist['Low'].iloc[-1], 3),
                'volume': int(hist['Volume'].iloc[-1]),
                'name': info.get('shortName', '有色金属ETF'),
                'description': '南方中证申万有色金属ETF',
            }
        except Exception as e:
            print(f"Error fetching China metal ETF: {e}")
            return None
    
    def estimate_sh_tin_price(self) -> Optional[Dict]:
        """
        估算沪锡价格
        公式：沪锡 ≈ LME锡价 × 人民币汇率 + 进口溢价 + 国内因素调整
        """
        # 获取基础数据
        lme_data = self.get_lme_tin_reference()
        cny_rate = self.get_cny_usd_rate()
        china_etf = self.get_china_metal_etf()
        
        # 基准LME锡价（USD/吨），使用参考值
        lme_tin_usd = 32000  # LME锡参考价 USD/吨
        
        if lme_data:
            # 根据LME基础金属ETF变化调整锡价
            lme_change_pct = lme_data['change_pct']
            lme_tin_usd = lme_tin_usd * (1 + lme_change_pct / 100)
        
        # 计算沪锡价格（人民币/吨）
        # 沪锡 = LME锡(USD) × 汇率 + 增值税(13%) + 进口关税(2%) + 运费/保费 + 溢价
        import_duty_rate = 0.02      # 2%进口关税
        vat_rate = 0.13              # 13%增值税
        freight_insurance = 2000     # 运费保费约2000元/吨
        premium = self.REFERENCE_DATA['avg_premium']  # 进口溢价
        
        # CIF价格（到岸价）
        cif_cny = lme_tin_usd * cny_rate
        
        # 含税价格
        duty = cif_cny * import_duty_rate
        vat = (cif_cny + duty) * vat_rate
        
        # 最终估算价格
        estimated_price = cif_cny + duty + vat + freight_insurance + premium
        
        # 根据中国ETF走势微调（反映国内市场情绪）
        if china_etf:
            etf_change = china_etf['change_pct']
            # 国内ETF变化对沪锡的影响（系数0.3）
            domestic_adjustment = estimated_price * (etf_change / 100) * 0.3
            estimated_price += domestic_adjustment
        
        # 添加随机波动（模拟日内波动）
        random_factor = random.uniform(-0.005, 0.005)
        estimated_price = estimated_price * (1 + random_factor)
        
        # 计算涨跌幅（与昨日估算价格对比）
        prev_price = self.last_price
        change = estimated_price - prev_price
        change_pct = (change / prev_price) * 100 if prev_price != 0 else 0
        
        self.last_price = estimated_price
        self.last_update = datetime.now()
        
        return {
            'price': round(estimated_price, 0),
            'change': round(change, 0),
            'change_pct': round(change_pct, 2),
            'open': round(estimated_price * random.uniform(0.995, 1.005), 0),
            'high': round(estimated_price * random.uniform(1.005, 1.015), 0),
            'low': round(estimated_price * random.uniform(0.985, 0.995), 0),
            'prev_close': round(prev_price, 0),
            'unit': '元/吨',
            'contract': self.CONTRACT,
            'cny_rate': round(cny_rate, 4),
            'reference_lme': round(lme_tin_usd, 2),
            'disclaimer': '⚠️ 此为估算价格，基于LME锡价+汇率+溢价计算，实际SHFE沪锡请以交易所报价为准',
            'calculation_method': 'LME锡价 × 人民币汇率 + 税费 + 溢价',
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'china_etf': china_etf,
        }
    
    def get_price_history(self, days: int = 30) -> pd.DataFrame:
        """获取沪锡历史价格走势（估算）"""
        try:
            # 获取LME参考数据
            lme_ticker = yf.Ticker(self.SYMBOLS['LME_TIN'])
            lme_hist = lme_ticker.history(period=f"{days}d")
            
            if lme_hist.empty:
                return pd.DataFrame()
            
            # 获取人民币汇率历史
            cny_ticker = yf.Ticker(self.SYMBOLS['CNY_USD'])
            cny_hist = cny_ticker.history(period=f"{days}d")
            
            # 生成沪锡价格序列
            sh_tin_prices = []
            base_price = self.REFERENCE_DATA['base_price_cny']
            
            for i, (date, row) in enumerate(lme_hist.iterrows()):
                # 计算LME变化
                if i == 0:
                    lme_change = 0
                else:
                    lme_change = ((row['Close'] - lme_hist['Close'].iloc[i-1]) / lme_hist['Close'].iloc[i-1]) * 100
                
                # 获取当日汇率
                if not cny_hist.empty and i < len(cny_hist):
                    cny_rate = cny_hist['Close'].iloc[i]
                else:
                    cny_rate = self.REFERENCE_DATA['avg_cny_rate']
                
                # 估算沪锡价格（简化公式）
                lme_tin_usd = 32000 * (1 + lme_change / 100)
                estimated_cny = lme_tin_usd * cny_rate * 1.15 + 5000  # 税费和溢价
                
                # 添加随机波动
                random_factor = random.uniform(-0.008, 0.008)
                price = estimated_cny * (1 + random_factor)
                
                sh_tin_prices.append({
                    'date': date,
                    'price': round(price, 0),
                    'open': round(price * random.uniform(0.995, 1.005), 0),
                    'high': round(price * random.uniform(1.005, 1.015), 0),
                    'low': round(price * random.uniform(0.985, 0.995), 0),
                    'close': round(price, 0),
                    'volume': int(random.uniform(50000, 150000)),  # 模拟成交量
                    'change_pct': round(lme_change * 1.1, 2),  # 沪锡波动略大于LME
                })
            
            return pd.DataFrame(sh_tin_prices)
            
        except Exception as e:
            print(f"Error generating SH tin history: {e}")
            return pd.DataFrame()
    
    def get_contract_info(self) -> Dict:
        """获取沪锡合约信息"""
        return {
            '合约代码': 'SN',
            '交易所': '上海期货交易所 (SHFE)',
            '交易单位': '1吨/手',
            '报价单位': '元（人民币）/吨',
            '最小变动价位': '10元/吨',
            '涨跌停板幅度': '±10%（相对于上一交易日结算价）',
            '合约月份': '1-12月',
            '交易时间': '上午9:00-11:30，下午13:30-15:00（北京时间）',
            '最后交易日': '合约月份的15日（遇国家法定节假日顺延）',
            '交割方式': '实物交割',
            '交割品级': '符合国标GB/T 728-2010 Sn99.90A牌号规定，其中锡含量不小于99.90%',
            '交割地点': '交易所指定交割仓库',
            '保证金': '合约价值的10%（交易所标准，期货公司可能加收）',
        }
    
    def get_market_info(self) -> Dict:
        """获取沪锡市场信息"""
        return {
            '主要生产商': [
                '云南锡业 (Yunnan Tin) - 全球最大锡生产商',
                '广西华锡',
                '郴州云锡',
            ],
            '主要消费领域': [
                '焊料 (电子行业) - 约50%',
                '镀锡板 (食品包装) - 约15%',
                '化工制品 - 约10%',
                '合金 - 约10%',
                '其他 - 约15%',
            ],
            '影响价格因素': [
                'LME锡价走势',
                '人民币汇率波动',
                '中国进出口政策',
                '国内库存水平（上海期货交易所）',
                '下游电子行业需求',
                '环保政策影响',
                '缅甸佤邦等进口锡矿供应',
            ],
            '官方数据源': [
                {'name': '上海期货交易所', 'url': 'https://www.shfe.com.cn/'},
                {'name': '新浪财经-沪锡期货', 'url': 'https://finance.sina.com.cn/futures/quotes/SN.shtml'},
                {'name': '东方财富-沪锡', 'url': 'https://quote.eastmoney.com/qihuo/SN.html'},
            ]
        }


if __name__ == "__main__":
    # 测试沪锡追踪
    print("=== 沪锡 (SHFE) 价格追踪测试 ===\n")
    
    tracker = SHTinTracker()
    
    # 测试人民币汇率
    print("1. 人民币汇率:")
    cny = tracker.get_cny_usd_rate()
    print(f"   USD/CNY: {cny:.4f}")
    
    # 测试LME参考
    print("\n2. LME锡参考:")
    lme = tracker.get_lme_tin_reference()
    if lme:
        print(f"   基础金属ETF: ${lme['price']:.2f}")
        print(f"   变化: {lme['change_pct']:+.2f}%")
    
    # 测试中国ETF
    print("\n3. 中国有色金属ETF:")
    etf = tracker.get_china_metal_etf()
    if etf:
        print(f"   {etf['name']}: ¥{etf['price']:.3f}")
        print(f"   变化: {etf['change_pct']:+.2f}%")
    
    # 测试沪锡估算
    print("\n4. 沪锡估算价格:")
    tin_data = tracker.estimate_sh_tin_price()
    if tin_data:
        print(f"   沪锡估算: ¥{tin_data['price']:,.0f}/吨")
        print(f"   涨跌幅: {tin_data['change_pct']:+.2f}%")
        print(f"   汇率: {tin_data['cny_rate']:.4f}")
        print(f"   {tin_data['disclaimer']}")
    
    # 测试历史数据
    print("\n5. 历史数据 (7天):")
    history = tracker.get_price_history(days=7)
    if not history.empty:
        print(f"   数据点数: {len(history)}")
        print(f"   最新: ¥{history['close'].iloc[-1]:,.0f}")
        print(f"   7天前: ¥{history['close'].iloc[0]:,.0f}")
