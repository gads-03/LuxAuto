# LuxAuto AI Chat Setup

This project uses Flask/Jinja/MySQL. The AI chat uses local Ollama, not React, Express, or Node.js.

## Files Added

- `app/routes/ai_chat.py` - Flask route `POST /ai-chat`
- `app/utils/web_search.py` - optional external search with `ddgs`
- `app/static/js/ai-chat.js` - floating chat behavior
- `app/static/css/ai-chat.css` - floating chat styling
- `app/templates/base.html` - chat widget loaded on every page
- `requirements.txt` - Python packages

## Install Python Packages

From the current LuxAuto project folder:

```powershell
cd "C:\Users\User\Desktop\LuxAuto - CGM Group\LuxAuto"
python -m pip install -r requirements.txt
```

If only the new optional search package is missing:

```powershell
python -m pip install ddgs
```

## Install Ollama

Download Ollama:

```text
https://ollama.com/download
```

Then run:

```powershell
ollama pull llama3.1
```

If Ollama is not already running:

```powershell
ollama serve
```

## Run The Website

```powershell
cd "C:\Users\User\Desktop\LuxAuto - CGM Group\LuxAuto"
python run.py
```

Open:

```text
http://127.0.0.1:5000
```

## How It Works

The chat sends `{ "message": "..." }` to `POST /ai-chat`.

The Flask route searches approved public listings first. In this project, approved public listings mean:

```text
is_available = true
is_sold = false
```

The assistant receives:

- the user's question
- matching LuxAuto listing data
- optional external web search results

External results are only used for general specs, comparisons, market info, or cars not found on LuxAuto. They are never treated as LuxAuto listings.

## Common Errors

If the chat says Ollama is not connected:

```powershell
ollama serve
```

If the model is missing:

```powershell
ollama pull llama3.1
```

If external web search does not work:

```powershell
python -m pip install ddgs
```

If Flask cannot connect to MySQL, make sure MySQL is running and `.env` still has the correct `DATABASE_URL`.
