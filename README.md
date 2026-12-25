# 💸 Serverless AI Expense Tracker

**Text your expenses. Let AI do the bookkeeping.**

![AWS](https://img.shields.io/badge/AWS-Serverless-FF9900)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Telegram](https://img.shields.io/badge/Telegram-Bot-26A5E4?logo=telegram&logoColor=white)
![Gemini](https://img.shields.io/badge/AI-Gemini-8E75B2)

An event-driven expense tracker that lives in Telegram. Log spending in plain English, and it extracts the details, categorizes them, stores them in DynamoDB and reports your monthly totals.

```text
You:  Spent 450 on coffee and sandwich at Blue Tokai
Bot:  extracts amount, category, merchant and notes, then saves them

You:  How much did I spend this month?
Bot:  returns your totals by category
```

## ✨ Highlights

- 🗣️ **Natural language logging:** no forms, menus or spreadsheets.
- 📊 **Instant summaries:** category-wise monthly totals on demand.
- ⚡ **Fully serverless:** pay-per-use, with no servers to manage or keep running.
- 🪶 **No third-party packages:** only the Python standard library (`urllib`) and `boto3`, which the Lambda runtime includes.

## 🏗️ Architecture

```mermaid
flowchart LR
    A[Telegram Bot] --> B[API Gateway<br/>HTTP API]
    B --> C[AWS Lambda<br/>Python 3.12]
    C <--> D[Gemini 3.5 Flash-Lite]
    C <--> E[(DynamoDB)]
    C --> A
```

## 🧰 Tech Stack

| Layer | Technology |
|---|---|
| Interface | Telegram Bot API |
| API | Amazon API Gateway (HTTP API) |
| Compute | AWS Lambda (Python 3.12) |
| AI | Gemini 3.5 Flash-Lite |
| Storage | Amazon DynamoDB (on-demand) |

## 🚀 Getting Started

### Prerequisites

- An AWS account
- A Telegram bot token from [@BotFather](https://t.me/BotFather)
- A Gemini API key

### 1. Create the DynamoDB table

| Setting | Value |
|---|---|
| Table name | `Expenses` |
| Partition key | `user_id` (String) |
| Sort key | `sk` (String) |
| Capacity mode | On-demand |

### 2. Create the IAM role

Create a Lambda execution role with:
- the `AWSLambdaBasicExecutionRole` managed policy
- `dynamodb:PutItem` and `dynamodb:Query`, scoped to the `Expenses` table

### 3. Deploy the Lambda function

Deploy `lambda_function.py` with the **Python 3.12** runtime and a **15s** timeout (recommended).

| Environment variable | Required | Description |
|---|---|---|
| `TELEGRAM_BOT_TOKEN` | Yes | Bot token from BotFather |
| `GEMINI_API_KEY` | Yes | Gemini API key |
| `DYNAMODB_TABLE` | No | Table name (default: `Expenses`) |

### 4. Set up API Gateway

Create an HTTP API with a `POST /webhook` route integrated with your Lambda function.

### 5. Register the Telegram webhook

```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook?url=<YOUR_API_GATEWAY_URL>/webhook"
```

Then send your bot a message and you're live. 🎉

## 🗺️ Roadmap

- [ ] Receipt scanning with Amazon S3 and Textract `AnalyzeExpense`
- [ ] Weekly budget alerts and digests with EventBridge and SNS
- [ ] Amazon Bedrock as the LLM backend, once account eligibility is enabled
