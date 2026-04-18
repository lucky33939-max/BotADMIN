NEW_DIR=~/vip666-bot2
MAIN_DIR=~/vip666-main

NEW_BOT_TOKEN='8677177286:AAEpFd9FCuYYcSQi1_NK96JFFtaEoSF1-78'
NEW_PORT='8091'
NEW_WEBHOOK_KEY='aaaabot'
NEW_SECRET='bot2_secret_123456'

mkdir -p "$NEW_DIR"

echo "===== COPY CODE ====="
rsync -a --delete \
  --exclude '.venv' \
  --exclude '.env' \
  --exclude '*.db' \
  "$MAIN_DIR"/ "$NEW_DIR"/

echo "===== REUSE VENV ====="
ln -sfn "$MAIN_DIR/.venv" "$NEW_DIR/.venv"

echo "===== SHARE DB ====="
cd "$NEW_DIR" || exit 1
for f in "$MAIN_DIR"/*.db; do
  [ -e "$f" ] || continue
  ln -sfn "$f" .
done

echo "===== CREATE NEW ENV ====="
cp "$MAIN_DIR/.env" "$NEW_DIR/.env"

python3 - <<PY
from pathlib import Path
p = Path("$NEW_DIR/.env")
lines = p.read_text(encoding="utf-8").splitlines()

env = {}
for line in lines:
    if "=" in line and not line.strip().startswith("#"):
        k,v = line.split("=",1)
        env[k] = v

env["BOT_TOKEN"] = "$NEW_BOT_TOKEN"
env["PORT"] = "$NEW_PORT"
env["BOT_BASE_URL"] = "https://bmt66666.top"
env["WEB_BASE_URL"] = "https://bmt66666.top"
env["TELEGRAM_SECRET_TOKEN"] = "$NEW_SECRET"

ordered = []
seen = set()
for line in lines:
    if "=" in line and not line.strip().startswith("#"):
        k,_ = line.split("=",1)
        if k in env:
            ordered.append(f"{k}={env[k]}")
            seen.add(k)
        else:
            ordered.append(line)
    else:
        ordered.append(line)

for k,v in env.items():
    if k not in seen:
        ordered.append(f"{k}={v}")

p.write_text("\n".join(ordered) + "\n", encoding="utf-8")
print("new .env written")
PY

echo "===== PATCH WEBHOOK PATH ====="
python3 - <<'PY'
from pathlib import Path
p = Path("app.py")
s = p.read_text(encoding="utf-8")

if 'WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhook").strip()' not in s:
    s = s.replace(
        'TELEGRAM_SECRET_TOKEN = os.getenv("TELEGRAM_SECRET_TOKEN", "").strip()\n',
        'TELEGRAM_SECRET_TOKEN = os.getenv("TELEGRAM_SECRET_TOKEN", "").strip()\nWEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/webhook").strip()\n'
    )

s = s.replace(
    '        webhook_url = f"{BOT_BASE_URL}/webhook"',
    '        webhook_url = f"{BOT_BASE_URL}{WEBHOOK_PATH}"'
)

s = s.replace(
    '@app.post("/webhook")',
    '@app.post(WEBHOOK_PATH)'
)

p.write_text(s, encoding="utf-8")
print("patched webhook path")
PY

echo "WEBHOOK_PATH=/webhook/${NEW_WEBHOOK_KEY}" >> .env

echo "===== COMPILE ====="
source .venv/bin/activate
python -m py_compile app.py || exit 1

echo "===== START BOT2 ====="
pkill -9 -f "uvicorn app:app --host 0.0.0.0 --port ${NEW_PORT}" || true
nohup .venv/bin/python -m uvicorn app:app --host 0.0.0.0 --port "${NEW_PORT}" > uvicorn.log 2>&1 &
sleep 3
tail -n 60 uvicorn.log

echo "===== ADD NGINX LOCATION ====="
cat > /etc/nginx/conf.d/bot2-webhook.conf <<NGINX
location = /webhook/${NEW_WEBHOOK_KEY} {
    proxy_pass http://127.0.0.1:${NEW_PORT}/webhook/${NEW_WEBHOOK_KEY};
    proxy_http_version 1.1;
    proxy_set_header Host \$host;
    proxy_set_header X-Real-IP \$remote_addr;
    proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto \$scheme;
}
NGINX

nginx -t && systemctl reload nginx

echo "===== SET WEBHOOK ====="
curl -s "https://api.telegram.org/bot${NEW_BOT_TOKEN}/deleteWebhook?drop_pending_updates=true"
echo
curl -s -X POST "https://api.telegram.org/bot${NEW_BOT_TOKEN}/setWebhook" \
  -d "url=https://bmt66666.top/webhook/${NEW_WEBHOOK_KEY}" \
  -d "secret_token=${NEW_SECRET}"
echo
curl -s "https://api.telegram.org/bot${NEW_BOT_TOKEN}/getWebhookInfo"
echo

echo "===== LOCAL TEST ====="
curl -i -X POST http://127.0.0.1:${NEW_PORT}/webhook/${NEW_WEBHOOK_KEY} \
  -H "Content-Type: application/json" \
  -H "X-Telegram-Bot-Api-Secret-Token: ${NEW_SECRET}" \
  -d '{"update_id":1,"message":{"message_id":1,"date":1710000000,"chat":{"id":8310432883,"type":"private"},"text":"/start","from":{"id":8310432883,"is_bot":false,"first_name":"owner"}}}'
echo
