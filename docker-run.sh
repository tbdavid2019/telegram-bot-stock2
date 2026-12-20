#!/bin/bash

# 檢查 .env 檔案是否存在
if [ ! -f .env ]; then
    echo "❌ 錯誤：找不到 .env 檔案"
    echo "請先複製 .env.example 為 .env，並填入正確的環境變數值"
    echo "執行：cp .env.example .env"
    exit 1
fi

# 安全檢查 TELEGRAM_BOT_TOKEN（不直接 source .env，避免特殊字元或指令注入）
if ! grep -Eq '^TELEGRAM_BOT_TOKEN=.+' .env; then
    echo "❌ 錯誤：TELEGRAM_BOT_TOKEN 未設定"
    exit 1
fi

# 建立 Docker 映像檔
echo "🔨 正在建立 Docker 映像檔..."
docker build -t tbdavid2019/telegram-bot-stock2:latest -t telegram-bot-stock2:latest .

# 執行 Docker 容器，並傳入環境變數
echo "🚀 正在啟動 Docker 容器..."
docker run -d \
    --name telegram-bot-stock2 \
    --restart unless-stopped \
    --label "com.centurylinklabs.watchtower.enable=true" \
    --label "com.centurylinklabs.watchtower.scope=stockbot" \
    --env-file .env \
    tbdavid2019/telegram-bot-stock2:latest

echo "✅ Docker 容器已啟動！"
echo "📊 查看日誌：docker logs -f telegram-bot-stock2"
echo "🛑 停止容器：docker stop telegram-bot-stock2"
echo "🗑️  刪除容器：docker rm telegram-bot-stock2"
