# 📊 大宗商品实时监控大屏

实时监控全球大宗商品价格走势，包含技术分析、价格报警、多货币支持等功能。

![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=for-the-badge&logo=Streamlit&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)

## ✨ 功能特性

### 📊 实时监控
- 29个商品品种实时价格
- 支持分类：能源、贵金属、LME金属、粮食、软商品、化肥相关
- 自动刷新，数据延迟约15分钟

### 📈 技术分析
- K线图 + MA移动平均线
- RSI相对强弱指标
- MACD趋势动量
- 布林带波动率通道
- 支撑阻力位
- K线形态识别（锤子线、吞没、十字星等）
- 交易建议（BUY/SELL/HOLD）

### 🔔 价格报警
- 设置价格阈值
- 高于/低于触发
- 报警历史记录

### 💱 多货币支持
- 支持 USD/CNY/EUR/JPY/GBP/AUD/CAD/CHF/HKD/SGD
- 实时汇率换算

### 💾 数据持久化
- SQLite数据库存储
- 历史数据查询
- CSV导出

## 🚀 快速开始

### 方式1：本地运行

```bash
cd commodity-dashboard
./run.sh
```

访问：http://localhost:8501

### 方式2：GitHub Codespaces（推荐）

1. Fork 或导入此仓库到你的 GitHub
2. 打开 GitHub 页面，点击 **Code** → **Codespaces** → **Create codespace**
3. 等待环境配置完成
4. 在终端运行：`./start.sh`
5. 点击弹出的 "Open in Browser" 即可访问公网地址

## 📁 项目结构

```
commodity-dashboard/
├── dashboard.py           # 主应用
├── data_fetcher.py        # 数据获取（Yahoo Finance）
├── database.py            # SQLite数据库
├── technical_analysis.py  # 技术指标分析
├── currency.py            # 多货币支持
├── requirements.txt       # 依赖
├── run.sh                 # 本地启动脚本
├── start.sh               # Codespaces启动脚本
└── .devcontainer/         # Codespaces配置
    └── devcontainer.json
```

## 🔧 配置说明

### 监控品种

在 `data_fetcher.py` 中修改 `COMMODITY_SYMBOLS` 添加/删除品种。

### 报警设置

在应用内 **🔔 价格报警** 页面添加规则。

### 数据存储

数据库文件：`commodity_data.db`

## ⚠️ 免责声明

本监控屏数据仅供参考，不构成投资建议。数据来源 Yahoo Finance，可能存在延迟。技术分析结果基于历史数据，不保证未来收益。

## 📄 License

MIT License
