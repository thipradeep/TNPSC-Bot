# TNPSC Group 4 PollQuiz Telegram Bot

A Telegram Quiz Poll bot for **TNPSC Group 4** preparation with **178 verified Previous Year Questions (2011–2025)** across **General Tamil, General English, General Studies, and Aptitude & Mental Ability**.

## Features
- **PollQuiz-Only Mode**: Native Telegram Quiz Polls (`Poll.QUIZ`)—no inline checkbox buttons.
- **Automated Schedule**: Sends **5 Quiz Polls every 10 minutes** (4 batches = 20 questions/day).
- **Instant Feedback + Reason**: Shows Right/Wrong immediately inside the poll and sends a detailed explanation message (`💡 விளக்கம்`) when you vote.
- **Filters**:
  - `/start` or `/pollquiz` — Start 5-question PollQuiz batches every 10 minutes
  - `/subject <tamil|english|gs|aptitude>` — Filter by subject
  - `/year <2011–2025>` — Filter by exam year
  - `/stats` — View your score and accuracy
  - `/stop` — Pause the 10-minute automatic schedule

## Quick Upload to GitHub
1. Unzip `tnpsc-group4-telegram-bot-github.zip` on your phone or PC.
2. Create a new repository on GitHub (e.g., `tnpsc-group4-telegram-bot`).
3. Upload all files inside the folder (or push via Git):
   ```bash
   git init
   git add .
   git commit -m "Add TNPSC Group 4 PollQuiz Telegram Bot"
   git branch -M main
   git remote add origin https://github.com/<your-username>/tnpsc-group4-telegram-bot.git
   git push -u origin main
   ```

## Running the Bot (Locally or on Render)
> **Security Note**: Never commit your real Bot Token to GitHub! `.gitignore` automatically ignores `.env`.

### Option A: Deploy 24/7 on Render (from GitHub)
1. Push this folder to GitHub.
2. In Render, click **New + -> Blueprint** (uses `render.yaml`) or **Background Worker**.
3. Add environment variable `TELEGRAM_BOT_TOKEN` with your `@BotFather` token and deploy.

### Option B: Run Locally (Termux / PC)
```bash
cp .env.example .env
# Edit .env and paste your TELEGRAM_BOT_TOKEN
pip install -r requirements.txt
python3 bot.py
```
