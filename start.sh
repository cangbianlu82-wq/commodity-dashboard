#!/bin/bash
# 启动脚本（用于 Codespaces）

echo "🚀 启动大宗商品监控屏..."
streamlit run dashboard.py --server.port 8501 --server.address 0.0.0.0
