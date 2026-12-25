import json
import os
import urllib.request
import urllib.error
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal
import boto3
from boto3.dynamodb.conditions import Key

# Configuration
TELEGRAM_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"].strip()
GEMINI_API_KEY = os.environ["GEMINI_API_KEY"].strip()
TABLE_NAME = os.environ.get("DYNAMODB_TABLE", "Expenses")
GEMINI_MODEL = "gemini-2.5-flash"

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)

# IST timezone (+5:30)
IST = timezone(timedelta(hours=5, minutes=30))


def send_telegram(chat_id, text):
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        urllib.request.urlopen(req, timeout=10)
    except urllib.error.HTTPError:
        # Fallback without Markdown if special characters cause a Telegram parse error
        payload.pop("parse_mode")
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=10)


def log_expense(user_id, amount, category, merchant, notes=""):
    now_ist = datetime.now(IST)
    date_str = now_ist.strftime("%Y-%m-%d")
    sk = f"TXN#{date_str}#{uuid.uuid4().hex[:6]}"
    item = {
        "user_id": str(user_id),
        "sk": sk,
        "amount": Decimal(str(round(float(amount), 2))),
        "currency": "INR",
        "category": category,
        "merchant": merchant,
        "notes": notes,
        "created_at": now_ist.isoformat(),
    }
    table.put_item(Item=item)
    return item


def get_monthly_summary(user_id, month_prefix):
    response = table.query(
        KeyConditionExpression=Key("user_id").eq(str(user_id))
        & Key("sk").begins_with(f"TXN#{month_prefix}")
    )
    items = response.get("Items", [])
    totals = {}
    grand_total = 0.0
    for item in items:
        cat = item.get("category", "Other")
        amt = float(item["amount"])
        totals[cat] = round(totals.get(cat, 0.0) + amt, 2)
        grand_total += amt
    return {
        "month": month_prefix,
        "count": len(items),
        "grand_total": round(grand_total, 2),
        "by_category": totals,
    }


def ask_gemini(user_text):
    today_ist = datetime.now(IST)
    current_month = today_ist.strftime("%Y-%m")
    system_prompt = f"""You are a personal expense tracker AI assistant.
Today's date (IST) is {today_ist.strftime('%Y-%m-%d')}. Current month is {current_month}.

Decide what the user wants to do and respond ONLY with a valid JSON object matching one of these 3 actions:

1. Logging an expense:
{{"action": "log", "amount": 450, "category": "Food & Dining", "merchant": "Blue Tokai", "notes": "coffee and lunch"}}
(Use clean categories like: Food & Dining, Transport, Groceries, Shopping, Bills & Utilities, Entertainment, Health, Travel, Other.)

2. Asking for spending summary/totals:
{{"action": "summary", "month": "{current_month}"}}
(Change "month" to YYYY-MM if the user asks about a different month.)

3. General chat, greeting, or unclear message:
{{"action": "chat", "reply": "Friendly short reply explaining they can send e.g. 'Spent 250 on lunch' or 'How much did I spend this month?'"}}
"""

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    body = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": [{"parts": [{"text": user_text}]}],
        "generationConfig": {"responseMimeType": "application/json"},
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        result = json.loads(resp.read().decode("utf-8"))
        raw_text = result["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(raw_text)


def lambda_handler(event, context):
    body = json.loads(event.get("body", "{}"))
    message = body.get("message")
    if not message or "text" not in message:
        return {"statusCode": 200, "body": "ignored"}

    chat_id = message["chat"]["id"]
    user_text = message["text"].strip()

    try:
        ai_data = ask_gemini(user_text)
        action = ai_data.get("action")

        if action == "log":
            amount = ai_data.get("amount")
            category = ai_data.get("category", "Other")
            merchant = ai_data.get("merchant", "Unknown")
            notes = ai_data.get("notes", user_text)
            if not amount:
                send_telegram(chat_id, "I couldn't find the amount. Try: `Spent 250 on lunch`")
            else:
                log_expense(chat_id, amount, category, merchant, notes)
                reply = (
                    f"✅ *Expense Saved*\n"
                    f"• *Amount:* ₹{amount}\n"
                    f"• *Category:* {category}\n"
                    f"• *Merchant:* {merchant}"
                )
                send_telegram(chat_id, reply)

        elif action == "summary":
            month = ai_data.get("month", datetime.now(IST).strftime("%Y-%m"))
            summary = get_monthly_summary(chat_id, month)
            if summary["count"] == 0:
                send_telegram(chat_id, f"No expenses logged yet for *{month}*.")
            else:
                lines = [
                    f"📊 *Spending Summary ({month})*",
                    f"Total: *₹{summary['grand_total']:.2f}* across {summary['count']} item(s)\n",
                ]
                for cat, amt in sorted(
                    summary["by_category"].items(), key=lambda x: -x[1]
                ):
                    lines.append(f"• {cat}: ₹{amt:.2f}")
                send_telegram(chat_id, "\n".join(lines))

        else:
            send_telegram(chat_id, ai_data.get("reply", "Send an expense like 'Spent 300 on Uber'!"))

    except Exception as e:
        print(f"Error: {e}")
        send_telegram(chat_id, f"⚠️ Something went wrong: {str(e)[:120]}")

    return {"statusCode": 200, "body": "ok"}
