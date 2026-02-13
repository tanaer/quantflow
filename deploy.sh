#!/bin/bash
# QuantFlow 部署脚本
# 自动部署到服务器

set -e

# 配置
GIT_REPO="https://github.com/tanaer/quantflow.git"
DEPLOY_DIR="/opt/quantflow"
SERVER_IP="149.104.5.72"
SERVER_USER="root"
SERVER_PASS="Gfb35GWY2wN9tMNP"

echo "=== QuantFlow 部署开始 ==="

# 检查Docker和Docker Compose
echo "检查Docker环境..."
docker --version
docker-compose --version

# 克隆代码
echo "拉取最新代码..."
cd $DEPLOY_DIR
git pull origin main

# 构建并启动服务
echo "构建Docker镜像..."
docker-compose build

echo "启动服务..."
docker-compose up -d

# 检查服务状态
echo "检查服务状态..."
docker-compose ps

# 检查日志
echo "检查API服务日志..."
docker-compose logs --tail=20 api

echo "=== 部署完成 ==="
echo "API地址: http://$SERVER_IP:8000"
echo "Swagger文档: http://$SERVER_IP:8000/docs"
