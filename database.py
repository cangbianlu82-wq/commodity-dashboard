"""
数据持久化模块 - SQLite
保存历史价格数据，支持分析和回测
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, List, Dict
import json

DB_PATH = Path(__file__).parent / "commodity_data.db"


class CommodityDatabase:
    """大宗商品数据库"""
    
    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(DB_PATH)
        self._init_db()
    
    def _init_db(self):
        """初始化数据库表"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 价格数据表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                price REAL NOT NULL,
                open_price REAL,
                high REAL,
                low REAL,
                volume INTEGER,
                change_pct REAL,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(symbol, timestamp)
            )
        ''')
        
        # 报警规则表
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                condition TEXT NOT NULL,  -- 'above' or 'below'
                threshold REAL NOT NULL,
                enabled INTEGER DEFAULT 1,
                triggered_at DATETIME,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 报警历史记录
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                alert_id INTEGER,
                name TEXT,
                price REAL,
                threshold REAL,
                condition TEXT,
                triggered_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # 每日统计数据
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS daily_stats (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT NOT NULL,
                name TEXT NOT NULL,
                date DATE NOT NULL,
                open_price REAL,
                high REAL,
                low REAL,
                close REAL,
                volume INTEGER,
                change_pct REAL,
                UNIQUE(symbol, date)
            )
        ''')
        
        conn.commit()
        conn.close()
    
    def save_price(self, symbol: str, name: str, data: Dict):
        """保存价格数据"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute('''
                INSERT OR REPLACE INTO price_history 
                (symbol, name, price, open_price, high, low, volume, change_pct, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                symbol, name, data.get('price'), data.get('open'),
                data.get('high'), data.get('low'), data.get('volume'),
                data.get('change_pct'), datetime.now()
            ))
            conn.commit()
        finally:
            conn.close()
    
    def save_prices_batch(self, category_data: Dict):
        """批量保存价格数据"""
        conn = sqlite3.connect(self.db_path)
        try:
            for category, items in category_data.items():
                for name, data in items.items():
                    from data_fetcher import CommodityDataFetcher
                    symbol = CommodityDataFetcher.get_symbol_from_name(name)
                    if symbol:
                        conn.execute('''
                            INSERT OR REPLACE INTO price_history 
                            (symbol, name, price, high, low, volume, change_pct, timestamp)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            symbol, name, data.get('price'),
                            data.get('high'), data.get('low'), data.get('volume'),
                            data.get('change_pct'), datetime.now()
                        ))
            conn.commit()
        finally:
            conn.close()
    
    def get_price_history(self, symbol: str, days: int = 30) -> pd.DataFrame:
        """获取历史价格数据"""
        conn = sqlite3.connect(self.db_path)
        try:
            query = '''
                SELECT * FROM price_history 
                WHERE symbol = ? 
                AND timestamp >= datetime('now', '-{} days')
                ORDER BY timestamp ASC
            '''.format(days)
            df = pd.read_sql_query(query, conn, params=(symbol,))
            return df
        finally:
            conn.close()
    
    def get_daily_ohlc(self, symbol: str, days: int = 30) -> pd.DataFrame:
        """获取日K线数据"""
        conn = sqlite3.connect(self.db_path)
        try:
            query = '''
                SELECT 
                    date(timestamp) as date,
                    MIN(price) as low,
                    MAX(price) as high,
                    (SELECT price FROM price_history p2 
                     WHERE p2.symbol = p1.symbol AND date(p2.timestamp) = date(p1.timestamp)
                     ORDER BY timestamp ASC LIMIT 1) as open,
                    (SELECT price FROM price_history p2 
                     WHERE p2.symbol = p1.symbol AND date(p2.timestamp) = date(p1.timestamp)
                     ORDER BY timestamp DESC LIMIT 1) as close,
                    SUM(volume) as volume
                FROM price_history p1
                WHERE symbol = ? 
                AND timestamp >= datetime('now', '-{} days')
                GROUP BY date(timestamp)
                ORDER BY date ASC
            '''.format(days)
            df = pd.read_sql_query(query, conn, params=(symbol,))
            return df
        finally:
            conn.close()
    
    # ========== 报警功能 ==========
    
    def add_alert(self, name: str, condition: str, threshold: float) -> int:
        """添加报警规则"""
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute('''
                INSERT INTO alerts (name, condition, threshold)
                VALUES (?, ?, ?)
            ''', (name, condition, threshold))
            conn.commit()
            return cursor.lastrowid
        finally:
            conn.close()
    
    def get_alerts(self, enabled_only: bool = True) -> List[Dict]:
        """获取报警规则列表"""
        conn = sqlite3.connect(self.db_path)
        try:
            query = '''
                SELECT id, name, condition, threshold, enabled, triggered_at, created_at
                FROM alerts
            '''
            if enabled_only:
                query += ' WHERE enabled = 1'
            query += ' ORDER BY created_at DESC'
            
            df = pd.read_sql_query(query, conn)
            return df.to_dict('records')
        finally:
            conn.close()
    
    def delete_alert(self, alert_id: int):
        """删除报警规则"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute('DELETE FROM alerts WHERE id = ?', (alert_id,))
            conn.commit()
        finally:
            conn.close()
    
    def toggle_alert(self, alert_id: int, enabled: bool):
        """启用/禁用报警"""
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute('UPDATE alerts SET enabled = ? WHERE id = ?', (1 if enabled else 0, alert_id))
            conn.commit()
        finally:
            conn.close()
    
    def check_alerts(self, current_data: Dict) -> List[Dict]:
        """检查是否触发报警"""
        conn = sqlite3.connect(self.db_path)
        triggered = []
        
        try:
            alerts = self.get_alerts(enabled_only=True)
            
            for alert in alerts:
                name = alert['name']
                condition = alert['condition']
                threshold = alert['threshold']
                alert_id = alert['id']
                
                # 获取当前价格
                current_price = None
                for category, items in current_data.items():
                    if name in items:
                        current_price = items[name].get('price')
                        break
                
                if current_price is None:
                    continue
                
                # 检查条件
                should_trigger = False
                if condition == 'above' and current_price > threshold:
                    should_trigger = True
                elif condition == 'below' and current_price < threshold:
                    should_trigger = True
                
                if should_trigger:
                    # 记录触发
                    conn.execute('''
                        UPDATE alerts SET triggered_at = ? WHERE id = ?
                    ''', (datetime.now(), alert_id))
                    
                    conn.execute('''
                        INSERT INTO alert_history (alert_id, name, price, threshold, condition)
                        VALUES (?, ?, ?, ?, ?)
                    ''', (alert_id, name, current_price, threshold, condition))
                    
                    triggered.append({
                        'id': alert_id,
                        'name': name,
                        'condition': condition,
                        'threshold': threshold,
                        'current_price': current_price,
                        'message': f"{name} 价格 {current_price} 已{('高于' if condition == 'above' else '低于')} 阈值 {threshold}"
                    })
            
            conn.commit()
        finally:
            conn.close()
        
        return triggered
    
    def get_alert_history(self, limit: int = 50) -> pd.DataFrame:
        """获取报警历史"""
        conn = sqlite3.connect(self.db_path)
        try:
            query = '''
                SELECT name, price, threshold, condition, triggered_at
                FROM alert_history
                ORDER BY triggered_at DESC
                LIMIT ?
            '''
            return pd.read_sql_query(query, conn, params=(limit,))
        finally:
            conn.close()
    
    def get_summary_stats(self) -> Dict:
        """获取数据汇总统计"""
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.cursor()
            
            # 总记录数
            cursor.execute('SELECT COUNT(*) FROM price_history')
            total_records = cursor.fetchone()[0]
            
            # 品种数量
            cursor.execute('SELECT COUNT(DISTINCT symbol) FROM price_history')
            symbol_count = cursor.fetchone()[0]
            
            # 数据时间范围
            cursor.execute('SELECT MIN(timestamp), MAX(timestamp) FROM price_history')
            date_range = cursor.fetchone()
            
            # 报警数量
            cursor.execute('SELECT COUNT(*) FROM alerts WHERE enabled = 1')
            active_alerts = cursor.fetchone()[0]
            
            return {
                'total_records': total_records,
                'symbol_count': symbol_count,
                'date_from': date_range[0],
                'date_to': date_range[1],
                'active_alerts': active_alerts
            }
        finally:
            conn.close()


if __name__ == "__main__":
    # 测试数据库
    db = CommodityDatabase()
    print("数据库初始化完成")
    
    # 测试保存数据
    db.save_price("CL=F", "WTI原油", {
        'price': 75.5,
        'high': 76.2,
        'low': 74.8,
        'volume': 100000,
        'change_pct': 1.2
    })
    
    print("保存测试数据完成")
    
    # 查询统计数据
    stats = db.get_summary_stats()
    print(f"统计: {stats}")
