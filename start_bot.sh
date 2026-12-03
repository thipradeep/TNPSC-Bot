#!/data/data/com.termux/files/usr/bin/bash
set -e
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi
while true; do
  python3 bot.py
  echo "Bot stopped. Restarting in 5 seconds..."
  sleep 5
done
