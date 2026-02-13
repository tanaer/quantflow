#!/bin/bash
# QuantFlow 服务器部署脚本
# 在服务器上运行此脚本进行部署

set -e

echo "=== QuantFlow 部署脚本 ==="
echo "开始部署..."

# 1. 安装必要软件
echo "[1/6] 检查并安装必要软件..."

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "安装 Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh
    rm get-docker.sh
fi

# 检查 Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "安装 Docker Compose..."
    curl -L "https://github.com/docker/compose/releases/download/v2.24.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
fi

# 2. 创建部署目录
echo "[2/6] 创建部署目录..."
DEPLOY_DIR="/opt/quantflow"
mkdir -p $DEPLOY_DIR
cd $DEPLOY_DIR

# 3. 克隆代码
echo "[3/6] 拉取最新代码..."
if [ -d ".git" ]; then
    git pull origin main
else
    git clone https://github.com/tanaer/quantflow.git .
fi

# 4. 配置环境变量
echo "[4/6] 配置环境变量..."
if [ ! -f ".env" ]; then
    cp .env.example .env
    echo "请编辑 .env 文件配置 API Keys"
    echo "完成后重新运行此脚本"
    exit 0
fi

# 5. 构建 Docker 镜像
echo "[5/6] 构建 Docker 镜像..."
docker-compose -f docker-compose.simple.yml build

# 6. 启动服务
echo "[6/6] 启动服务..."
docker-compose -f docker-compose.simple.yml up -d

# 检查状态
echo ""
echo "=== 部署完成 ==="
echo "服务状态:"
docker-compose -f docker-compose.simple.yml ps

echo ""
echo "API 地址: http://your-server-ip:8000"
echo "健康检查: http://your-server-ip:8000/health"
echo "Swagger文档: http://your-server-ip:8000/docs"

# 查看日志
echo ""
echo "最近日志:"
docker-compose -f docker-compose.simple.yml logs --tail=10
