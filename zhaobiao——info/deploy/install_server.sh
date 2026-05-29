#!/usr/bin/env bash
set -euo pipefail

APP_DIR="/opt/zhaobiao_info"

cd "$APP_DIR"
python3 -m venv .venv
. .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

sudo cp deploy/zhaobiao.service /etc/systemd/system/zhaobiao.service
sudo systemctl daemon-reload
sudo systemctl enable --now zhaobiao

sudo cp deploy/nginx-zhaobiao.conf /etc/nginx/conf.d/zhaobiao.conf
sudo nginx -t
sudo systemctl reload nginx

echo "部署完成：http://175.178.35.185"
