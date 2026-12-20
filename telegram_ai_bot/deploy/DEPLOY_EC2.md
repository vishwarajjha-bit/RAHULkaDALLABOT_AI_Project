# AWS EC2 Deployment Guide (Hinglish + English)

Is guide se aap apna Telegram AI bot **AWS EC2 (Ubuntu 22.04/24.04)** par **24/7 auto-restart** ke saath chala sakte ho.

> **Security Tip:** Apni `.pem` key, `BOT_TOKEN`, `API_HASH`, ya `APINEX_API_KEY` kabhi kisi chat ya Git repo me mat daalna.

---

## Step 1: EC2 Instance Launch Karein
1. AWS Console -> **EC2** -> **Launch Instance**
2. **OS:** Ubuntu Server **22.04 LTS** or **24.04 LTS** (64-bit)
3. **Instance Type:** `t3.micro` (Free tier eligible, 1–5 accounts ke liye kaafi) ya `t3.small` (10+ accounts ke liye smooth)
4. **Key Pair:** Nayi `.pem` key create karke apne PC me save karein
5. **Security Group:** Sirf **SSH (port 22)** allow rakhein (bot polling use karta hai, koi inbound web port nahi chahiye!)

## Step 2: SSH se EC2 Connect Karein
```bash
chmod 400 your-key.pem
ssh -i your-key.pem ubuntu@YOUR_EC2_PUBLIC_IP
```

## Step 3: Code EC2 pe Laayein (GitHub Sync ke baad)
```bash
git clone https://github.com/YOUR_USERNAME/YOUR_REPO.git
cd YOUR_REPO/telegram_ai_bot
```

## Step 4: One-Command Setup Chalayein
```bash
bash deploy/ec2_setup.sh
```
Ye script automatically:
- Python venv & saari `requirements.txt` packages install karegi
- `.env` banayegi aur ek fresh **`SESSION_ENCRYPTION_KEY`** auto-generate karegi
- `telegram-ai-bot` **systemd service** set karegi (crash ya EC2 reboot pe auto-restart!)
- Unit tests run karegi

## Step 5: Real Keys Bharein aur Start Karein
```bash
nano .env
```
`BOT_TOKEN`, `API_ID`, `API_HASH`, `ADMIN_IDS`, aur `APINEX_API_KEY` daal kar save karein (`Ctrl+O`, `Enter`, `Ctrl+X`).

Phir bot start karein:
```bash
sudo systemctl start telegram-ai-bot
sudo systemctl status telegram-ai-bot
```

## Useful Commands
- **Live logs dekho:** `sudo journalctl -u telegram-ai-bot -f`
- **Bot restart karo:** `sudo systemctl restart telegram-ai-bot`
- **Bot stop karo:** `sudo systemctl stop telegram-ai-bot`
- **Git pull & update:**
  ```bash
  git pull && .venv/bin/pip install -r requirements.txt && sudo systemctl restart telegram-ai-bot
  ```
