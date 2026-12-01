#!/bin/bash
# Показывает актуальные ссылки на игру «Выживание на архипелаге».
#
# Локальная ссылка постоянна (служба island-game), а публичная —
# бесплатный туннель Cloudflare (служба island-tunnel): она работает
# с любого устройства, но при перезапуске туннеля адрес меняется,
# поэтому актуальный всегда смотрим здесь.

echo "Домашняя сеть (постоянная):"
echo "  http://mac-ubuntu.local:8000/browser/"
echo "  http://$(hostname -I | awk '{print $1}'):8000/browser/"
echo
echo "Интернет (туннель Cloudflare, адрес меняется при перезапуске):"
URL=$(journalctl --user -u island-tunnel.service --no-pager \
      | grep -o "https://[a-z0-9-]*\.trycloudflare\.com" | tail -1)
if [ -n "$URL" ]; then
  echo "  $URL/browser/"
else
  echo "  туннель ещё не поднялся — попробуй через полминуты"
fi
