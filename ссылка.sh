#!/bin/bash
# Показывает актуальные ссылки на игру «Выживание на архипелаге».
#
# Локальная ссылка постоянна (служба island-game). Публичных туннеля
# два: основной — Cloudflare (служба island-tunnel), запасной —
# localhost.run (служба island-tunnel-lhr). Бесплатные адреса меняются
# при перезапуске, поэтому актуальные всегда смотрим здесь.

echo "Домашняя сеть (постоянная):"
echo "  http://mac-ubuntu.local:8000/browser/"
echo "  http://$(hostname -I | awk '{print $1}'):8000/browser/"
echo
echo "Интернет, туннель Cloudflare (быстрый, когда сеть даёт UDP):"
URL=$(journalctl --user -u island-tunnel --no-pager \
      | grep -o "https://[a-z0-9-]*\.trycloudflare\.com" | tail -1)
echo "  ${URL:-ещё не поднялся}/browser/"
echo
echo "Интернет, туннель localhost.run (запасной, работает по TCP):"
URL=$(journalctl --user -u island-tunnel-lhr --no-pager \
      | grep -o "https://[a-zA-Z0-9.-]*\.lhr\.life" | tail -1)
echo "  ${URL:-ещё не поднялся}/browser/"
