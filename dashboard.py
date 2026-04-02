"""
大宗商品实时监控大屏 v2.0
增强功能：数据持久化、多货币、技术指标、价格报警
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import time
from datetime import datetime, timedelta

from data_fetcher import CommodityDataFetcher, CATEGORIES, get_lme_inventory_mock
from database import CommodityDatabase
from technical_analysis import (
    analyze_technical, calculate_support_resistance, 
    get_candlestick_patterns, calculate_sma, calculate_rsi, calculate_macd
)
from currency import get_converter
from utils import (
    format_datetime_chinese, format_date_chinese, 
    get_yahoo_finance_url, create_html_link, create_html_price
)
from tin_data import TinPriceTracker
from jkm_data import JKMTracker
from sh_tin_data import SHTinTracker

# 页面配置
st.set_page_config(
    page_title="大宗商品实时监控 v2.0",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# 自定义CSS样式
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        font-weight: bold;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 0.5rem;
    }
    .sub-header {
        font-size: 1.2rem;
        color: #666;
        text-align: center;
        margin-bottom: 2rem;
    }
    .category-title {
        font-size: 1.5rem;
        font-weight: bold;
        color: white;
        margin: 20px 0 10px 0;
        padding: 10px 15px;
        background: linear-gradient(90deg, #1f77b4 0%, #4a90e2 100%);
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
    }
    .metric-positive {
        color: #00cc00 !important;
        font-weight: bold;
    }
    .metric-negative {
        color: #ff4444 !important;
        font-weight: bold;
    }
    .update-time {
        text-align: center;
        color: #888;
        font-size: 0.9rem;
        margin-top: 20px;
    }
    .alert-box {
        padding: 10px 15px;
        border-radius: 5px;
        margin: 10px 0;
    }
    .alert-triggered {
        background-color: #ffebee;
        border-left: 4px solid #f44336;
    }
    .recommendation-buy {
        color: #00cc00;
        font-weight: bold;
        font-size: 1.2rem;
    }
    .recommendation-sell {
        color: #ff4444;
        font-weight: bold;
        font-size: 1.2rem;
    }
    .recommendation-hold {
        color: #ff9800;
        font-weight: bold;
        font-size: 1.2rem;
    }
    .indicator-card {
        background-color: #f8f9fa;
        border-radius: 8px;
        padding: 15px;
        margin: 5px 0;
    }
</style>
""", unsafe_allow_html=True)

# 初始化资源
@st.cache_resource
def get_resources():
    return {
        'fetcher': CommodityDataFetcher(),
        'db': CommodityDatabase(),
        'currency': get_converter()
    }

resources = get_resources()
fetcher = resources['fetcher']
db = resources['db']
conv = resources['currency']

# ========== 侧边栏配置 ==========
with st.sidebar:
    st.title("⚙️ 监控设置")
    
    # 页面切换
    page = st.radio(
        "选择页面",
        ["📊 实时监控", "📈 技术分析", "🔔 价格报警", "💱 多货币", "📋 数据管理"],
        index=0
    )
    
    st.divider()
    
    # 通用设置
    if page == "📊 实时监控":
        st.subheader("显示设置")
        
        # 自动刷新
        auto_refresh = st.checkbox("自动刷新", value=True)
        refresh_interval = st.slider("刷新间隔(秒)", min_value=10, max_value=300, value=60, step=10)
        
        # 图表设置
        show_charts = st.checkbox("显示趋势图", value=True)
        chart_period = st.selectbox(
            "图表周期",
            ["1周", "1月", "3月", "6月", "1年"],
            index=2
        )
        
        # 分类选择
        st.subheader("监控分类")
        selected_categories = []
        for cat in CATEGORIES.keys():
            if st.checkbox(cat, value=True, key=f"cat_{cat}"):
                selected_categories.append(cat)
        
        st.divider()
        
        # 手动刷新
        if st.button("🔄 立即刷新", use_container_width=True):
            st.cache_data.clear()
            st.rerun()

# ========== 辅助函数 ==========

def get_period_code(period_str: str) -> str:
    """转换周期字符串"""
    period_map = {"1周": "1wk", "1月": "1mo", "3月": "3mo", "6月": "6mo", "1年": "1y"}
    return period_map.get(period_str, "3mo")

def format_price_with_currency(price: float, currency: str) -> str:
    """格式化货币价格"""
    return conv.format_price(price, currency)

# ========== 页面：实时监控 ==========

if page == "📊 实时监控":
    st.markdown('<div class="main-header">📊 大宗商品实时监控大屏</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="sub-header">实时监控全球大宗商品价格走势 | 数据延迟约15分钟</div>', unsafe_allow_html=True)
    
    # 获取数据
    @st.cache_data(ttl=60)
    def fetch_all_data():
        data = fetcher.get_all_data()
        # 保存到数据库
        db.save_prices_batch(data)
        return data
    
    all_data = fetch_all_data()
    
    # 检查报警
    triggered_alerts = db.check_alerts(all_data)
    if triggered_alerts:
        st.warning("🔔 **价格报警触发！**")
        for alert in triggered_alerts:
            st.error(f"⚠️ {alert['message']}")
    
    # 显示分类数据
    for category in selected_categories:
        if category not in all_data or not all_data[category]:
            continue
        
        st.markdown(f'<div class="category-title">{category}</div>', unsafe_allow_html=True)
        
        data = all_data[category]
        items = list(data.items())
        
        if items:
            n_items = len(items)
            n_cols = min(4, n_items)
            cols = st.columns(n_cols)
            
            for idx, (name, info) in enumerate(items):
                col = cols[idx % n_cols]
                
                with col:
                    price = info['price']
                    change_pct = info['change_pct']
                    symbol = fetcher.get_symbol_from_name(name)
                    
                    # 涨跌颜色
                    if change_pct > 0:
                        change_color = "#00cc00"
                        change_icon = "▲"
                    elif change_pct < 0:
                        change_color = "#ff4444"
                        change_icon = "▼"
                    else:
                        change_color = "#888888"
                        change_icon = "-"
                    
                    # 格式化价格
                    price_str = f"${price:.2f}" if price >= 100 else f"${price:.4f}"
                    
                    # 创建可点击的卡片
                    quote_url = get_yahoo_finance_url(symbol)
                    chart_url = get_yahoo_finance_url(symbol, 'chart')
                    
                    card_html = f'''
                    <div style="
                        background: linear-gradient(135deg, #f5f7fa 0%, #e4e8ec 100%);
                        border-radius: 12px;
                        padding: 16px;
                        margin: 8px 0;
                        box-shadow: 0 2px 8px rgba(0,0,0,0.1);
                        border-left: 4px solid {change_color};
                    ">
                        <div style="font-size: 14px; color: #666; margin-bottom: 8px;">
                            <a href="{quote_url}" target="_blank" style="color: #1f77b4; text-decoration: none; font-weight: 600;">
                                📈 {name}
                            </a>
                        </div>
                        <div style="font-size: 24px; font-weight: bold; color: #333; margin-bottom: 4px;">
                            <a href="{chart_url}" target="_blank" style="color: #333; text-decoration: none;">
                                {price_str}
                            </a>
                        </div>
                        <div style="font-size: 14px; color: {change_color}; font-weight: 600;">
                            {change_icon} {change_pct:+.2f}%
                        </div>
                    </div>
                    '''
                    
                    st.markdown(card_html, unsafe_allow_html=True)
                    
                    with st.expander("详情"):
                        st.write(f"**涨跌额:** {info['change']:+.4f}")
                        st.write(f"**昨收:** ${info['prev_close']}")
                        st.write(f"**最高:** ${info['high']}")
                        st.write(f"**最低:** ${info['low']}")
                        st.write(f"**成交量:** {info['volume']:,}")
                        st.markdown(f"[🔗 查看Yahoo行情]({quote_url}) | [📊 查看图表]({chart_url})")
            
            # 趋势图
            if show_charts and n_items > 0:
                st.subheader(f"{category} - 价格走势")
                
                fig = make_subplots(
                    rows=1, 
                    cols=min(3, n_items),
                    subplot_titles=[name for name, _ in items[:3]],
                    shared_yaxes=False
                )
                
                for idx, (name, _) in enumerate(items[:3]):
                    try:
                        symbol = fetcher.get_symbol_from_name(name)
                        hist_data = fetcher.get_historical_data(symbol, get_period_code(chart_period))
                        if hist_data is not None and not hist_data.empty:
                            fig.add_trace(
                                go.Scatter(
                                    x=hist_data.index,
                                    y=hist_data['Close'],
                                    mode='lines',
                                    name=name,
                                    line=dict(width=2),
                                    fill='tozeroy',
                                    fillcolor='rgba(31, 119, 180, 0.1)'
                                ),
                                row=1, col=idx+1
                            )
                    except:
                        pass
                
                fig.update_layout(
                    height=300,
                    showlegend=False,
                    margin=dict(l=20, r=20, t=40, b=20)
                )
                
                # 设置中文日期格式
                fig.update_xaxes(
                    tickformat="%m月%d日",
                    hoverformat="%Y年%m月%d日"
                )
                
                st.plotly_chart(fig, use_container_width=True)
        
        st.divider()
    
    # ===== 锡 (Tin) 专属监控面板 =====
    st.markdown('<div class="category-title">🔩 锡 (Tin) 专项监控</div>', unsafe_allow_html=True)
    
    # 初始化锡追踪器
    tin_tracker = TinPriceTracker()
    tin_data = tin_tracker.estimate_tin_price()
    
    if tin_data:
        col1, col2, col3 = st.columns([2, 2, 3])
        
        with col1:
            # 锡价格卡片
            change_color = "#00cc00" if tin_data['change_pct'] >= 0 else "#ff4444"
            change_icon = "▲" if tin_data['change_pct'] >= 0 else "▼"
            
            st.markdown(f'''
            <div style="
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                border-radius: 15px;
                padding: 20px;
                color: white;
                box-shadow: 0 4px 15px rgba(0,0,0,0.2);
            ">
                <div style="font-size: 16px; opacity: 0.9; margin-bottom: 10px;">
                    🔩 LME 锡 (估算)
                </div>
                <div style="font-size: 32px; font-weight: bold; margin-bottom: 5px;">
                    ${tin_data['price']:,.2f}
                </div>
                <div style="font-size: 14px; opacity: 0.9;">
                    USD/吨
                </div>
                <div style="
                    font-size: 18px; 
                    font-weight: 600; 
                    margin-top: 10px;
                    color: {'#90EE90' if tin_data['change_pct'] >= 0 else '#FFB6C1'};
                ">
                    {change_icon} {tin_data['change_pct']:+.2f}%
                </div>
            </div>
            ''', unsafe_allow_html=True)
            
            st.caption(f"⏰ {format_date_chinese(tin_data['timestamp'])}")
        
        with col2:
            # 基础金属参考
            if tin_data.get('base_metal_data'):
                base = tin_data['base_metal_data']
                st.markdown(f'''
                <div style="
                    background: #f8f9fa;
                    border-radius: 10px;
                    padding: 15px;
                    border-left: 4px solid #1f77b4;
                ">
                    <div style="font-size: 14px; color: #666; margin-bottom: 8px;">
                        📊 基础金属参考 (DBB)
                    </div>
                    <div style="font-size: 20px; font-weight: bold; color: #333;">
                        ${base['price']:.2f}
                    </div>
                    <div style="font-size: 13px; color: {'#00cc00' if base['change_pct'] >= 0 else '#ff4444'};">
                        {base['change_pct']:+.2f}%
                    </div>
                    <div style="font-size: 11px; color: #999; margin-top: 8px;">
                        相关性: 0.6-0.7
                    </div>
                </div>
                ''', unsafe_allow_html=True)
            
            # 说明
            st.info(f"""
            **说明:** {tin_data['disclaimer']}
            
            **参考来源:** {tin_data['reference']}
            """)
        
        with col3:
            # 锡价格走势图
            tin_history = tin_tracker.get_tin_price_history(days=30)
            if not tin_history.empty:
                fig_tin = go.Figure()
                
                fig_tin.add_trace(go.Scatter(
                    x=tin_history['date'],
                    y=tin_history['close'],
                    mode='lines',
                    name='锡价格',
                    line=dict(color='#667eea', width=2),
                    fill='tozeroy',
                    fillcolor='rgba(102, 126, 234, 0.1)'
                ))
                
                fig_tin.add_trace(go.Scatter(
                    x=tin_history['date'],
                    y=tin_history['high'],
                    mode='lines',
                    name='最高',
                    line=dict(color='#00cc00', width=1, dash='dot')
                ))
                
                fig_tin.add_trace(go.Scatter(
                    x=tin_history['date'],
                    y=tin_history['low'],
                    mode='lines',
                    name='最低',
                    line=dict(color='#ff4444', width=1, dash='dot')
                ))
                
                fig_tin.update_layout(
                    title="📈 锡价格走势 (30天)",
                    yaxis_title="价格 (USD/吨)",
                    xaxis_title="日期",
                    height=300,
                    showlegend=True,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1)
                )
                
                # 设置中文日期格式
                fig_tin.update_xaxes(
                    tickformat="%m月%d日",
                    hoverformat="%Y年%m月%d日"
                )
                
                st.plotly_chart(fig_tin, use_container_width=True)
            
            # LME官方链接
            st.markdown("""
            🔗 **官方数据源:**
            - [LME Tin 官方页面](https://www.lme.com/en/Metals/Non-ferrous/Tin)
            - [Fastmarkets 锡价格](https://www.fastmarkets.com/)
            """)
    
    st.divider()
    
    # ===== 沪锡 (SHFE Tin) 专属监控面板 =====
    st.markdown('<div class="category-title">🇨🇳 沪锡 (SHFE) 专项监控</div>', unsafe_allow_html=True)
    
    # 初始化沪锡追踪器
    sh_tin_tracker = SHTinTracker()
    sh_tin_data = sh_tin_tracker.estimate_sh_tin_price()
    
    if sh_tin_data:
        col1, col2, col3 = st.columns([2, 2, 3])
        
        with col1:
            # 沪锡价格卡片
            change_color = "#00cc00" if sh_tin_data['change_pct'] >= 0 else "#ff4444"
            change_icon = "▲" if sh_tin_data['change_pct'] >= 0 else "▼"
            
            st.markdown(f'''
            <div style="
                background: linear-gradient(135deg, #e53935 0%, #e35d5b 100%);
                border-radius: 15px;
                padding: 20px;
                color: white;
                box-shadow: 0 4px 15px rgba(0,0,0,0.2);
            ">
                <div style="font-size: 16px; opacity: 0.9; margin-bottom: 10px;">
                    🇨🇳 沪锡 SN (估算)
                </div>
                <div style="font-size: 28px; font-weight: bold; margin-bottom: 5px;">
                    ¥{sh_tin_data['price']:,.0f}
                </div>
                <div style="font-size: 14px; opacity: 0.9;">
                    元/吨
                </div>
                <div style="
                    font-size: 18px; 
                    font-weight: 600; 
                    margin-top: 10px;
                    color: {'#90EE90' if sh_tin_data['change_pct'] >= 0 else '#FFB6C1'};
                ">
                    {change_icon} {sh_tin_data['change_pct']:+.2f}%
                </div>
            </div>
            ''', unsafe_allow_html=True)
            
            st.caption(f"⏰ {format_date_chinese(sh_tin_data['timestamp'])}")
            
            # 日内数据
            st.markdown(f"""
            **日内最高:** ¥{sh_tin_data['high']:,.0f}  
            **日内最低:** ¥{sh_tin_data['low']:,.0f}  
            **昨收:** ¥{sh_tin_data['prev_close']:,.0f}
            """)
        
        with col2:
            # 汇率和参考数据
            st.markdown(f"""
            <div style="
                background: #f8f9fa;
                border-radius: 10px;
                padding: 15px;
                border-left: 4px solid #e53935;
            ">
                <div style="font-size: 14px; color: #666; margin-bottom: 12px;">
                    💱 汇率与参考
                </div>
                <div style="margin-bottom: 10px;">
                    <span style="font-size: 13px; color: #999;">USD/CNY:</span>
                    <span style="font-size: 16px; font-weight: 600;">{sh_tin_data['cny_rate']:.4f}</span>
                </div>
                <div style="margin-bottom: 10px;">
                    <span style="font-size: 13px; color: #999;">LME参考:</span>
                    <span style="font-size: 16px; font-weight: 600;">${sh_tin_data['reference_lme']:,.0f}</span>
                </div>
            </div>
            """, unsafe_allow_html=True)
            
            # 中国有色金属ETF
            if sh_tin_data.get('china_etf'):
                etf = sh_tin_data['china_etf']
                etf_color = '#00cc00' if etf['change_pct'] >= 0 else '#ff4444'
                st.markdown(f"""
                <div style="
                    background: #fff3e0;
                    border-radius: 10px;
                    padding: 12px;
                    margin-top: 10px;
                    border-left: 4px solid #ff9800;
                ">
                    <div style="font-size: 12px; color: #666;">
                        📊 中国有色金属ETF
                    </div>
                    <div style="font-size: 16px; font-weight: 600;">
                        ¥{etf['price']:.3f}
                    </div>
                    <div style="color: {etf_color}; font-size: 13px;">
                        {etf['change_pct']:+.2f}%
                    </div>
                </div>
                """, unsafe_allow_html=True)
            
            # 合约信息
            with st.expander("📋 合约信息"):
                contract = sh_tin_data['contract']
                st.write(f"**交易所:** {contract['exchange']}")
                st.write(f"**交易单位:** {contract['contract_size']}吨/手")
                st.write(f"**最小变动:** {contract['min_price_tick']}元/吨")
                st.write(f"**交易时间:** 09:00-11:30, 13:30-15:00")
            
            # 说明
            st.info(f"""
            **说明:** {sh_tin_data['disclaimer']}
            
            **计算方式:** {sh_tin_data['calculation_method']}
            """)
        
        with col3:
            # 沪锡价格走势图
            sh_tin_history = sh_tin_tracker.get_price_history(days=30)
            if not sh_tin_history.empty:
                fig_sh_tin = go.Figure()
                
                # K线数据准备
                fig_sh_tin.add_trace(go.Candlestick(
                    x=sh_tin_history['date'],
                    open=sh_tin_history['open'],
                    high=sh_tin_history['high'],
                    low=sh_tin_history['low'],
                    close=sh_tin_history['close'],
                    name='沪锡K线',
                    increasing_line_color='#e53935',
                    decreasing_line_color='#00cc00'
                ))
                
                fig_sh_tin.update_layout(
                    title="📈 沪锡价格走势 (30天)",
                    yaxis_title="价格 (元/吨)",
                    xaxis_title="日期",
                    height=350,
                    xaxis_rangeslider_visible=False,
                )
                
                # 设置中文日期格式
                fig_sh_tin.update_xaxes(
                    tickformat="%m月%d日",
                    hoverformat="%Y年%m月%d日"
                )
                
                st.plotly_chart(fig_sh_tin, use_container_width=True)
                
                # 成交量
                fig_vol_sh = go.Figure()
                fig_vol_sh.add_trace(go.Bar(
                    x=sh_tin_history['date'],
                    y=sh_tin_history['volume'],
                    name='成交量',
                    marker_color='rgba(229, 57, 53, 0.6)'
                ))
                fig_vol_sh.update_layout(
                    title="📊 成交量",
                    height=150,
                    showlegend=False,
                    margin=dict(l=40, r=20, t=30, b=20)
                )
                fig_vol_sh.update_xaxes(
                    tickformat="%m月%d日"
                )
                st.plotly_chart(fig_vol_sh, use_container_width=True)
            
            # 官方数据源链接
            st.markdown("""
            🔗 **官方数据源:**
            - [上海期货交易所](https://www.shfe.com.cn/)
            - [新浪财经-沪锡](https://finance.sina.com.cn/futures/quotes/SN.shtml)
            - [东方财富-沪锡](https://quote.eastmoney.com/qihuo/SN.html)
            """)
    
    st.divider()
    
    # ===== 天然气 JKM 专属监控面板 =====
    st.markdown('<div class="category-title">🔥 天然气 JKM 专项监控</div>', unsafe_allow_html=True)
    
    # 初始化 JKM 追踪器
    jkm_tracker = JKMTracker()
    jkm_data = jkm_tracker.get_jkm_data()
    comparison_data = jkm_tracker.get_comparison_data()
    
    if jkm_data:
        col1, col2, col3 = st.columns([2, 2, 3])
        
        with col1:
            # JKM 价格卡片
            change_color = "#00cc00" if jkm_data['change_pct'] >= 0 else "#ff4444"
            change_icon = "▲" if jkm_data['change_pct'] >= 0 else "▼"
            
            st.markdown(f'''
            <div style="
                background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
                border-radius: 15px;
                padding: 20px;
                color: white;
                box-shadow: 0 4px 15px rgba(0,0,0,0.2);
            ">
                <div style="font-size: 16px; opacity: 0.9; margin-bottom: 10px;">
                    🔥 JKM LNG 期货
                </div>
                <div style="font-size: 32px; font-weight: bold; margin-bottom: 5px;">
                    ${jkm_data['price']:.3f}
                </div>
                <div style="font-size: 14px; opacity: 0.9;">
                    USD/MMBtu
                </div>
                <div style="
                    font-size: 18px; 
                    font-weight: 600; 
                    margin-top: 10px;
                    color: {'#90EE90' if jkm_data['change_pct'] >= 0 else '#FFB6C1'};
                ">
                    {change_icon} {jkm_data['change_pct']:+.2f}%
                </div>
            </div>
            ''', unsafe_allow_html=True)
            
            st.caption(f"⏰ {format_date_chinese(jkm_data['timestamp'])}")
            
            # 日内高低
            st.markdown(f"""
            **日内最高:** ${jkm_data['high']:.3f}  
            **日内最低:** ${jkm_data['low']:.3f}  
            **昨收:** ${jkm_data['prev_close']:.3f}
            """)
        
        with col2:
            # 全球天然气对比
            st.markdown("""
            <div style="
                background: #f8f9fa;
                border-radius: 10px;
                padding: 15px;
                border-left: 4px solid #f5576c;
            ">
                <div style="font-size: 14px; color: #666; margin-bottom: 12px;">
                    🌍 全球天然气价格对比
                </div>
            """, unsafe_allow_html=True)
            
            if comparison_data:
                for name, data in comparison_data.items():
                    flag = {'JKM': '🔥', 'NG': '🇺🇸', 'TTF': '🇪🇺'}.get(name, '📊')
                    change_color = '#00cc00' if data['change_pct'] >= 0 else '#ff4444'
                    st.markdown(f"""
                    <div style="margin-bottom: 10px;">
                        <span style="font-size: 16px;">{flag} <b>{name}</b></span><br>
                        <span style="font-size: 18px; font-weight: 600;">${data['price']:.3f}</span>
                        <span style="color: {change_color}; font-size: 13px;">{data['change_pct']:+.2f}%</span>
                        <span style="color: #999; font-size: 11px;">{data['unit']}</span>
                    </div>
                    """, unsafe_allow_html=True)
            
            st.markdown("</div>", unsafe_allow_html=True)
            
            # 说明
            st.info(f"""
            **JKM (Japan Korea Marker)**
            
            亚洲 LNG 现货市场基准价格，主要反映日本、韩国、中国的 LNG 进口成本。
            
            **合约规格:**
            - 单位: USD/MMBtu
            - 交易所: CME
            - 合约规模: 100 MMBtu
            """)
        
        with col3:
            # JKM 价格走势图
            jkm_history = jkm_tracker.get_price_history(days=30)
            if not jkm_history.empty:
                fig_jkm = go.Figure()
                
                # 收盘价
                fig_jkm.add_trace(go.Scatter(
                    x=jkm_history['date'],
                    y=jkm_history['close'],
                    mode='lines',
                    name='JKM 收盘价',
                    line=dict(color='#f5576c', width=2),
                    fill='tozeroy',
                    fillcolor='rgba(245, 87, 108, 0.1)'
                ))
                
                # 最高最低价区域
                fig_jkm.add_trace(go.Scatter(
                    x=jkm_history['date'],
                    y=jkm_history['high'],
                    mode='lines',
                    name='最高',
                    line=dict(color='#00cc00', width=1, dash='dot'),
                    showlegend=False
                ))
                
                fig_jkm.add_trace(go.Scatter(
                    x=jkm_history['date'],
                    y=jkm_history['low'],
                    mode='lines',
                    name='最低',
                    line=dict(color='#ff4444', width=1, dash='dot'),
                    fill='tonexty',
                    fillcolor='rgba(0,0,0,0.05)',
                    showlegend=False
                ))
                
                fig_jkm.update_layout(
                    title="📈 JKM 天然气价格走势 (30天)",
                    yaxis_title="价格 (USD/MMBtu)",
                    xaxis_title="日期",
                    height=300,
                    showlegend=True,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                    hovermode='x unified'
                )
                
                # 设置中文日期格式
                fig_jkm.update_xaxes(
                    tickformat="%m月%d日",
                    hoverformat="%Y年%m月%d日"
                )
                
                st.plotly_chart(fig_jkm, use_container_width=True)
            
            # 全球对比走势图
            st.subheader("🌍 全球天然气价格对比")
            comparison_history = jkm_tracker.get_all_gas_comparison_history(days=30)
            if not comparison_history.empty:
                fig_compare = go.Figure()
                
                colors = {'JKM': '#f5576c', 'NG': '#1f77b4', 'TTF': '#2ca02c'}
                
                for col in ['JKM', 'NG', 'TTF']:
                    if col in comparison_history.columns:
                        fig_compare.add_trace(go.Scatter(
                            x=comparison_history['date'],
                            y=comparison_history[col],
                            mode='lines',
                            name=col,
                            line=dict(color=colors.get(col, '#333'), width=2)
                        ))
                
                fig_compare.update_layout(
                    yaxis_title="价格",
                    xaxis_title="日期",
                    height=250,
                    showlegend=True,
                    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="center", x=0.5),
                    hovermode='x unified'
                )
                
                # 设置中文日期格式
                fig_compare.update_xaxes(
                    tickformat="%m月%d日",
                    hoverformat="%Y年%m月%d日"
                )
                
                st.plotly_chart(fig_compare, use_container_width=True)
            
            # 官方数据源链接
            st.markdown("""
            🔗 **官方数据源:**
            - [CME JKM 期货](https://www.cmegroup.com/markets/energy/natural-gas/japan-korea-marker.html)
            - [Platts JKM 评估](https://www.spglobal.com/commodityinsights/)
            - [ICE JKM 期货](https://www.theice.com/products/59867269/Japan-Korea-Marker-LNG-Futures)
            """)
    
    st.divider()
    
    # LME库存面板
    st.markdown('<div class="category-title">📦 LME 库存数据（参考）</div>', unsafe_allow_html=True)
    lme_data = get_lme_inventory_mock()
    st.dataframe(lme_data, use_container_width=True, hide_index=True)
    
    # 更新时间（中文格式）
    update_time_chinese = format_datetime_chinese(datetime.now(), 'full')
    st.markdown(f'<div class="update-time">⏰ 最后更新: {update_time_chinese}</div>', unsafe_allow_html=True)
    
    # 自动刷新
    if auto_refresh:
        time.sleep(0.1)
        st.markdown(f"<meta http-equiv='refresh' content='{refresh_interval}'>", unsafe_allow_html=True)

# ========== 页面：技术分析 ==========

elif page == "📈 技术分析":
    st.markdown('<div class="main-header">📈 技术分析</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">专业技术指标分析 | 支撑阻力 | K线形态识别</div>', unsafe_allow_html=True)
    
    # 选择品种
    col1, col2 = st.columns([2, 1])
    
    with col1:
        all_items = []
        for cat, items in CATEGORIES.items():
            all_items.extend([(f"{cat} - {item}", item) for item in items])
        
        selected_item = st.selectbox(
            "选择品种",
            options=[item[0] for item in all_items],
            format_func=lambda x: x
        )
        
        selected_name = dict(all_items)[selected_item]
    
    with col2:
        analysis_period = st.selectbox(
            "分析周期",
            ["3月", "6月", "1年"],
            index=0
        )
    
    # 获取数据并分析
    symbol = fetcher.get_symbol_from_name(selected_name)
    if symbol:
        with st.spinner("正在分析..."):
            hist_data = fetcher.get_historical_data(symbol, get_period_code(analysis_period))
        
        if hist_data is not None and not hist_data.empty:
            # 准备数据
            df = pd.DataFrame({
                'open': hist_data['Open'],
                'high': hist_data['High'],
                'low': hist_data['Low'],
                'close': hist_data['Close'],
                'volume': hist_data['Volume']
            })
            
            # 技术分析
            indicators = analyze_technical(df)
            sr_levels = calculate_support_resistance(df)
            patterns = get_candlestick_patterns(df)
            
            if indicators:
                # 布局
                col_left, col_right = st.columns([2, 1])
                
                with col_left:
                    st.subheader("📊 K线图")
                    
                    # 计算MA
                    df['MA20'] = calculate_sma(df['close'], 20)
                    df['MA50'] = calculate_sma(df['close'], 50)
                    
                    # K线图
                    fig = go.Figure()
                    
                    fig.add_trace(go.Candlestick(
                        x=df.index,
                        open=df['open'],
                        high=df['high'],
                        low=df['low'],
                        close=df['close'],
                        name='K线'
                    ))
                    
                    fig.add_trace(go.Scatter(
                        x=df.index, y=df['MA20'],
                        mode='lines', name='MA20',
                        line=dict(color='orange', width=1)
                    ))
                    
                    fig.add_trace(go.Scatter(
                        x=df.index, y=df['MA50'],
                        mode='lines', name='MA50',
                        line=dict(color='blue', width=1)
                    ))
                    
                    # 支撑阻力线
                    if sr_levels:
                        fig.add_hline(y=sr_levels['resistance'], line_dash="dash", 
                                    line_color="red", annotation_text="阻力")
                        fig.add_hline(y=sr_levels['support'], line_dash="dash", 
                                    line_color="green", annotation_text="支撑")
                    
                    fig.update_layout(
                        height=500,
                        xaxis_rangeslider_visible=False,
                        yaxis_title='价格',
                    )
                    
                    # 设置中文日期格式
                    fig.update_xaxes(
                        tickformat="%m月%d日",
                        hoverformat="%Y年%m月%d日"
                    )
                    
                    st.plotly_chart(fig, use_container_width=True)
                    
                    # 成交量
                    st.subheader("📊 成交量")
                    fig_vol = go.Figure()
                    fig_vol.add_trace(go.Bar(
                        x=df.index,
                        y=df['volume'],
                        name='成交量',
                        marker_color='rgba(31, 119, 180, 0.5)'
                    ))
                    fig_vol.update_layout(height=200)
                    
                    # 设置中文日期格式
                    fig_vol.update_xaxes(
                        tickformat="%m月%d日",
                        hoverformat="%Y年%m月%d日"
                    )
                    
                    st.plotly_chart(fig_vol, use_container_width=True)
                
                with col_right:
                    st.subheader("📈 技术指标")
                    
                    # 交易建议
                    rec_class = f"recommendation-{indicators.recommendation.lower()}"
                    st.markdown(f"<div class='{rec_class}'>💡 建议: {indicators.recommendation}</div>", 
                              unsafe_allow_html=True)
                    
                    st.divider()
                    
                    # 趋势和动量
                    trend_emoji = "📈" if indicators.trend == "bullish" else "📉" if indicators.trend == "bearish" else "➡️"
                    momentum_emoji = "🔥" if indicators.momentum == "overbought" else "❄️" if indicators.momentum == "oversold" else "⚖️"
                    
                    st.write(f"**{trend_emoji} 趋势:** {indicators.trend.upper()}")
                    st.write(f"**{momentum_emoji} 动量:** {indicators.momentum.upper()}")
                    
                    st.divider()
                    
                    # 关键指标
                    st.write(f"**当前价格:** ${indicators.current_price}")
                    st.write(f"**RSI(14):** {indicators.rsi_14}")
                    st.write(f"**波动率:** {indicators.volatility_20d}%")
                    
                    st.divider()
                    
                    # 移动平均线
                    st.write(f"**MA20:** ${indicators.sma_20}")
                    st.write(f"**MA50:** ${indicators.sma_50}")
                    if indicators.sma_200:
                        st.write(f"**MA200:** ${indicators.sma_200}")
                    
                    st.divider()
                    
                    # MACD
                    st.write(f"**MACD:** {indicators.macd}")
                    st.write(f"**Signal:** {indicators.macd_signal}")
                    
                    st.divider()
                    
                    # 布林带
                    st.write(f"**布林上轨:** ${indicators.bb_upper}")
                    st.write(f"**布林中轨:** ${indicators.bb_middle}")
                    st.write(f"**布林下轨:** ${indicators.bb_lower}")
                    
                    st.divider()
                    
                    # 支撑阻力
                    st.subheader("🎯 支撑阻力")
                    if sr_levels:
                        st.write(f"**阻力位:** ${sr_levels['resistance']}")
                        st.write(f"**枢轴点:** ${sr_levels['pivot']}")
                        st.write(f"**支撑位:** ${sr_levels['support']}")
                    
                    # K线形态
                    if patterns:
                        st.divider()
                        st.subheader("🕯️ K线形态")
                        for pattern in patterns:
                            st.write(f"• {pattern}")
        else:
            st.error("无法获取历史数据")

# ========== 页面：价格报警 ==========

elif page == "🔔 价格报警":
    st.markdown('<div class="main-header">🔔 价格报警</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">设置价格阈值，自动监控并提醒</div>', unsafe_allow_html=True)
    
    col1, col2 = st.columns([1, 1])
    
    with col1:
        st.subheader("➕ 添加报警规则")
        
        all_items = []
        for cat, items in CATEGORIES.items():
            all_items.extend(items)
        
        alert_name = st.selectbox("选择品种", options=all_items)
        alert_condition = st.radio("条件", ["above", "below"], 
                                   format_func=lambda x: "高于" if x == "above" else "低于")
        alert_threshold = st.number_input("阈值", min_value=0.0, value=100.0, step=0.1)
        
        if st.button("添加报警", use_container_width=True):
            alert_id = db.add_alert(alert_name, alert_condition, alert_threshold)
            st.success(f"✅ 报警规则 #{alert_id} 已添加")
            time.sleep(1)
            st.rerun()
    
    with col2:
        st.subheader("📋 当前报警规则")
        
        alerts = db.get_alerts(enabled_only=False)
        if alerts:
            for alert in alerts:
                col_a, col_b, col_c = st.columns([3, 1, 1])
                
                with col_a:
                    condition_str = "高于" if alert['condition'] == 'above' else "低于"
                    st.write(f"**{alert['name']}** {condition_str} {alert['threshold']}")
                
                with col_b:
                    enabled = st.toggle("启用", value=bool(alert['enabled']), 
                                       key=f"toggle_{alert['id']}")
                    if enabled != bool(alert['enabled']):
                        db.toggle_alert(alert['id'], enabled)
                        st.rerun()
                
                with col_c:
                    if st.button("🗑️", key=f"del_{alert['id']}"):
                        db.delete_alert(alert['id'])
                        st.rerun()
        else:
            st.info("暂无报警规则")
    
    st.divider()
    
    # 报警历史
    st.subheader("📜 报警历史")
    history = db.get_alert_history(limit=20)
    if not history.empty:
        # 转换日期为中文格式
        if 'triggered_at' in history.columns:
            history['triggered_at'] = history['triggered_at'].apply(
                lambda x: format_date_chinese(str(x)) if x else x
            )
            history = history.rename(columns={'triggered_at': '触发时间'})
        # 翻译列名
        column_names = {
            'name': '品种',
            'price': '触发价格',
            'threshold': '阈值',
            'condition': '条件'
        }
        history = history.rename(columns=column_names)
        # 翻译条件
        if '条件' in history.columns:
            history['条件'] = history['条件'].map({'above': '高于', 'below': '低于'})
        st.dataframe(history, use_container_width=True, hide_index=True)
    else:
        st.info("暂无报警记录")

# ========== 页面：多货币 ==========

elif page == "💱 多货币":
    st.markdown('<div class="main-header">💱 多货币汇率</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">实时汇率换算 | 支持10种主要货币</div>', unsafe_allow_html=True)
    
    # 汇率表
    st.subheader("📊 当前汇率 (以USD为基准)")
    
    rates = conv.get_all_rates('USD')
    
    rate_data = []
    for currency, rate in rates.items():
        info = conv.get_currency_info(currency)
        rate_data.append({
            '货币': f"{info['flag']} {currency}",
            '名称': info['name'],
            '汇率': rate,
            '100 USD': rate * 100
        })
    
    rate_df = pd.DataFrame(rate_data)
    st.dataframe(rate_df, use_container_width=True, hide_index=True)
    
    st.divider()
    
    # 换算器
    st.subheader("🔄 汇率换算")
    
    col1, col2, col3 = st.columns([2, 1, 2])
    
    with col1:
        amount = st.number_input("金额", min_value=0.0, value=100.0, step=1.0)
        from_currency = st.selectbox("从", list(conv.CURRENCIES.keys()), index=0)
    
    with col2:
        st.write("")
        st.write("")
        st.button("⇄", on_click=lambda: None)
    
    with col3:
        st.write("**结果**")
        to_currency = st.selectbox("到", list(conv.CURRENCIES.keys()), index=1)
        
        result = conv.convert(amount, from_currency, to_currency)
        st.markdown(f"## {conv.format_price(result, to_currency)}")
        
        rate = conv.get_rate(from_currency, to_currency)
        st.caption(f"1 {from_currency} = {rate:.4f} {to_currency}")
    
    st.divider()
    
    # 应用到商品价格
    st.subheader("💰 商品多货币价格")
    
    display_currency = st.selectbox("显示货币", list(conv.CURRENCIES.keys()), index=1)
    
    # 获取最新数据
    all_data = fetcher.get_all_data()
    
    price_data = []
    for category, items in all_data.items():
        for name, info in items.items():
            usd_price = info['price']
            converted = conv.convert(usd_price, 'USD', display_currency)
            price_data.append({
                '品种': name,
                '分类': category,
                f'价格 ({display_currency})': round(converted, 2),
                '涨跌%': info['change_pct']
            })
    
    price_df = pd.DataFrame(price_data)
    st.dataframe(price_df, use_container_width=True, hide_index=True)

# ========== 页面：数据管理 ==========

elif page == "📋 数据管理":
    st.markdown('<div class="main-header">📋 数据管理</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">查看统计数据 | 导出数据 | 数据库维护</div>', unsafe_allow_html=True)
    
    # 统计信息
    st.subheader("📊 数据统计")
    
    stats = db.get_summary_stats()
    
    col1, col2, col3, col4 = st.columns(4)
    
    with col1:
        st.metric("总记录数", stats['total_records'])
    with col2:
        st.metric("品种数量", stats['symbol_count'])
    with col3:
        st.metric("活跃报警", stats['active_alerts'])
    with col4:
        st.metric("数据天数", 
                 (datetime.now() - datetime.fromisoformat(stats['date_from'].replace('Z', '+00:00').replace('+00:00', ''))).days 
                 if stats['date_from'] else 0)
    
    # 显示数据时间范围
    if stats['date_from'] and stats['date_to']:
        date_from_cn = format_date_chinese(stats['date_from'].split('T')[0] if 'T' in str(stats['date_from']) else str(stats['date_from']))
        date_to_cn = format_date_chinese(stats['date_to'].split('T')[0] if 'T' in str(stats['date_to']) else str(stats['date_to']))
        st.caption(f"📅 数据范围: {date_from_cn} 至 {date_to_cn}")
    
    st.divider()
    
    # 历史数据查询
    st.subheader("🔍 历史数据查询")
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        all_items = []
        for cat, items in CATEGORIES.items():
            all_items.extend(items)
        
        query_item = st.selectbox("选择品种", options=all_items, key="query_item")
    
    with col2:
        query_days = st.number_input("天数", min_value=1, max_value=365, value=30)
    
    if st.button("查询"):
        symbol = fetcher.get_symbol_from_name(query_item)
        if symbol:
            hist_df = db.get_price_history(symbol, query_days)
            if not hist_df.empty:
                # 转换日期为中文格式
                if 'timestamp' in hist_df.columns:
                    hist_df['timestamp'] = hist_df['timestamp'].apply(
                        lambda x: format_date_chinese(str(x)) if x else x
                    )
                # 翻译列名
                column_names = {
                    'symbol': '代码',
                    'name': '名称',
                    'price': '价格',
                    'open_price': '开盘价',
                    'high': '最高',
                    'low': '最低',
                    'volume': '成交量',
                    'change_pct': '涨跌幅%',
                    'timestamp': '时间'
                }
                hist_df = hist_df.rename(columns=column_names)
                st.dataframe(hist_df, use_container_width=True, hide_index=True)
                
                # 导出CSV（保留原始格式）
                hist_df_export = db.get_price_history(symbol, query_days)
                csv = hist_df_export.to_csv(index=False)
                st.download_button(
                    label="⬇️ 下载CSV",
                    data=csv,
                    file_name=f"{query_item}_history_{query_days}days.csv",
                    mime="text/csv"
                )
            else:
                st.info("该品种暂无历史数据，请等待数据收集")

# ========== 页脚 ==========

st.divider()
st.caption("""
**免责声明:** 本监控屏数据仅供参考，不构成投资建议。数据来源Yahoo Finance，可能存在延迟。
技术分析结果基于历史数据，不保证未来收益。
""")
