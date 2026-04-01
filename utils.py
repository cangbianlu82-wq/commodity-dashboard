"""
工具函数模块
中文日期格式化、链接生成等
"""

from datetime import datetime
from typing import Optional

# 中文星期映射
WEEKDAY_MAP = {
    0: '周一',
    1: '周二',
    2: '周三',
    3: '周四',
    4: '周五',
    5: '周六',
    6: '周日',
}

# 中文月份映射
MONTH_MAP = {
    1: '1月', 2: '2月', 3: '3月', 4: '4月',
    5: '5月', 6: '6月', 7: '7月', 8: '8月',
    9: '9月', 10: '10月', 11: '11月', 12: '12月'
}


def format_datetime_chinese(dt: Optional[datetime] = None, format_type: str = 'full') -> str:
    """
    格式化日期时间为中文格式
    
    Args:
        dt: datetime对象，默认为当前时间
        format_type: 'full'(完整), 'date'(仅日期), 'time'(仅时间), 'short'(简短)
    
    Returns:
        格式化后的中文字符串
    """
    if dt is None:
        dt = datetime.now()
    
    weekday = WEEKDAY_MAP.get(dt.weekday(), '')
    month = MONTH_MAP.get(dt.month, f'{dt.month}月')
    
    if format_type == 'full':
        return f"{dt.year}年{month}{dt.day}日 {weekday} {dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    elif format_type == 'date':
        return f"{dt.year}年{month}{dt.day}日 {weekday}"
    elif format_type == 'time':
        return f"{dt.hour:02d}:{dt.minute:02d}:{dt.second:02d}"
    elif format_type == 'short':
        return f"{month}{dt.day}日 {dt.hour:02d}:{dt.minute:02d}"
    elif format_type == 'compact':
        return f"{dt.month}/{dt.day} {weekday} {dt.hour:02d}:{dt.minute:02d}"
    else:
        return dt.strftime('%Y-%m-%d %H:%M:%S')


def format_date_chinese(date_str: str) -> str:
    """
    将日期字符串转换为中文格式
    
    Args:
        date_str: 格式为 '2024-01-15' 或包含时间的字符串
    
    Returns:
        中文字符串，如 '2024年1月15日 周一'
    """
    try:
        # 尝试解析带时间的格式
        if ' ' in date_str:
            dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
        else:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
        
        weekday = WEEKDAY_MAP.get(dt.weekday(), '')
        month = MONTH_MAP.get(dt.month, f'{dt.month}月')
        
        if ' ' in date_str:
            return f"{dt.year}年{month}{dt.day}日 {weekday} {dt.hour:02d}:{dt.minute:02d}"
        else:
            return f"{dt.year}年{month}{dt.day}日 {weekday}"
    except:
        return date_str


def get_yahoo_finance_url(symbol: str, type: str = 'quote') -> str:
    """
    生成Yahoo Finance链接
    
    Args:
        symbol: 股票/期货代码，如 'CL=F', 'GC=F'
        type: 'quote'(行情), 'chart'(图表), 'history'(历史数据)
    
    Returns:
        Yahoo Finance URL
    """
    base_url = "https://finance.yahoo.com"
    
    if type == 'quote':
        return f"{base_url}/quote/{symbol}"
    elif type == 'chart':
        return f"{base_url}/chart/{symbol}"
    elif type == 'history':
        return f"{base_url}/quote/{symbol}/history"
    else:
        return f"{base_url}/quote/{symbol}"


def create_clickable_name(name: str, symbol: str) -> str:
    """
    创建可点击的商品名称（Markdown链接格式）
    
    Args:
        name: 显示名称，如 'WTI原油'
        symbol: Yahoo代码，如 'CL=F'
    
    Returns:
        Markdown格式的链接字符串
    """
    url = get_yahoo_finance_url(symbol)
    return f"[{name}]({url})"


def create_clickable_price(price: float, symbol: str, currency: str = '$') -> str:
    """
    创建可点击的价格（Markdown链接格式）
    
    Args:
        price: 价格数值
        symbol: Yahoo代码
        currency: 货币符号
    
    Returns:
        Markdown格式的链接字符串
    """
    url = get_yahoo_finance_url(symbol, 'chart')
    price_str = f"{currency}{price:.2f}" if price >= 100 else f"{currency}{price:.4f}"
    return f"[{price_str}]({url})"


def create_html_link(text: str, url: str, style: str = '') -> str:
    """
    创建HTML格式的链接（用于更复杂的样式控制）
    
    Args:
        text: 显示文本
        url: 链接地址
        style: 额外的CSS样式
    
    Returns:
        HTML字符串
    """
    default_style = "color: #1f77b4; text-decoration: none; font-weight: 500;"
    if style:
        style = default_style + style
    else:
        style = default_style
    
    return f'<a href="{url}" target="_blank" style="{style}">{text}</a>'


def create_html_price(price: float, symbol: str, change_pct: float = 0, currency: str = '$') -> str:
    """
    创建HTML格式的可点击价格，带涨跌颜色
    
    Args:
        price: 价格
        symbol: Yahoo代码
        change_pct: 涨跌幅（用于颜色判断）
        currency: 货币符号
    
    Returns:
        HTML字符串
    """
    url = get_yahoo_finance_url(symbol, 'chart')
    
    # 价格颜色
    if change_pct > 0:
        color = "#00cc00"  # 绿色
    elif change_pct < 0:
        color = "#ff4444"  # 红色
    else:
        color = "#333333"  # 灰色
    
    price_str = f"{currency}{price:.2f}" if price >= 100 else f"{currency}{price:.4f}"
    
    return f'<a href="{url}" target="_blank" style="color: {color}; text-decoration: none; font-weight: bold; font-size: 1.1em;">{price_str}</a>'


# 用于streamlit的HTML包装器
def make_clickable_df(df, name_col='name', symbol_col='symbol', price_col='price', change_col='change_pct'):
    """
    将DataFrame的名称和价格列转换为可点击的HTML
    
    Args:
        df: 原始DataFrame
        name_col: 名称列
        symbol_col: 代码列
        price_col: 价格列
        change_col: 涨跌幅列
    
    Returns:
        转换后的DataFrame
    """
    df = df.copy()
    
    # 转换名称为可点击链接
    if name_col in df.columns and symbol_col in df.columns:
        df[name_col] = df.apply(
            lambda row: create_html_link(row[name_col], get_yahoo_finance_url(row[symbol_col])),
            axis=1
        )
    
    # 转换价格为可点击链接（带颜色）
    if price_col in df.columns and symbol_col in df.columns:
        change_col_actual = change_col if change_col in df.columns else None
        df[price_col] = df.apply(
            lambda row: create_html_price(
                row[price_col], 
                row[symbol_col],
                row[change_col_actual] if change_col_actual else 0
            ),
            axis=1
        )
    
    return df


if __name__ == "__main__":
    # 测试中文日期
    print("=== 中文日期测试 ===")
    now = datetime.now()
    print(f"完整格式: {format_datetime_chinese(now, 'full')}")
    print(f"日期格式: {format_datetime_chinese(now, 'date')}")
    print(f"时间格式: {format_datetime_chinese(now, 'time')}")
    print(f"简短格式: {format_datetime_chinese(now, 'short')}")
    
    print("\n=== 日期字符串转换 ===")
    print(f"转换: {format_date_chinese('2024-01-15')}")
    print(f"转换: {format_date_chinese('2024-01-15 14:30:00')}")
    
    print("\n=== Yahoo Finance链接 ===")
    print(f"WTI原油: {get_yahoo_finance_url('CL=F')}")
    print(f"黄金图表: {get_yahoo_finance_url('GC=F', 'chart')}")
    
    print("\n=== 可点击链接 ===")
    print(create_clickable_name("WTI原油", "CL=F"))
    print(create_clickable_price(75.5, "CL=F", 1.2))
