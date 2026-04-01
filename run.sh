#!/bin/bash

# 大宗商品监控屏启动脚本

cd "$(dirname "$0")"

echo "🚀 启动大宗商品实时监控屏..."
echo ""

# 检查虚拟环境
if [ ! -d ".venv" ]; then
    echo "📦 创建虚拟环境..."
    python3 -m venv .venv
fi

# 激活虚拟环境
source .venv/bin/activate

# 安装依赖
echo "📥 安装依赖..."
pip install -q -r requirements.txt

# 启动应用
echo ""
echo "🌐 启动 Streamlit 应用..."
echo "应用将在浏览器中打开，地址: http://localhost:8501"
echo ""
streamlit run dashboard.py
