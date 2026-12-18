#!/bin/bash
# 双击启动：后台起服务，再用默认浏览器打开管理端
cd "$(dirname "$0")/.." || exit 1
python3 scripts/appctl.py start
python3 scripts/appctl.py open
sleep 1
