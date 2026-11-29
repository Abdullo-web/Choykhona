#!/bin/sh
# Запуск «Чайхана CRM» на этом компьютере и адрес для телефонов в той же Wi-Fi.
set -e
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  echo "Нет файла .env. Сделайте: cp .env.example .env — и поменяйте пароли (см. README)."
  exit 1
fi
docker compose up -d --build
PORT=$(grep -E '^FRONTEND_PORT=' .env | cut -d= -f2)
PORT=${PORT:-3000}
IP=$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || hostname -I 2>/dev/null | awk '{print $1}' || true)
echo ""
echo "Чайхана CRM запущена."
echo "  На этом компьютере:            http://localhost:$PORT"
if [ -n "$IP" ]; then
  echo "  С телефона (в той же Wi-Fi):   http://$IP:$PORT"
fi
