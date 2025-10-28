import asyncio, json, subprocess, sqlite3
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from scraper import fetch_page_text
from datetime import datetime

DB_FILE = 'price_history.db'
app = FastAPI()

conn = sqlite3.connect(DB_FILE)
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS prices (url TEXT, title TEXT, price TEXT, date TEXT)''')
conn.commit()
conn.close()

class URLIn(BaseModel):
    url: str

@app.post("/summarize")
async def summarize(payload: URLIn):
    url = payload.url
    if not (url.startswith('http://') or url.startswith('https://')):
        raise HTTPException(status_code=400, detail='Invalid URL')
    scraped = await fetch_page_text(url)
    title = scraped.get('title', '')
    price = scraped.get('price', 'unknown')
    text = scraped.get('text', '')
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('INSERT INTO prices VALUES (?, ?, ?, ?)', (url, title, price, datetime.now().isoformat()))
    conn.commit()
    conn.close()
    prompt = f"You are an objective shopping assistant. Product title: {title}\\nCurrent price: {price}\\nPage text:\\n{text[:3500]}\\nProduce a JSON with fields: verdict, pros, cons, who_for."
    try:
        proc = subprocess.run(['ollama', 'run', 'llama3', '--prompt', prompt], capture_output=True, text=True, timeout=60)
        llm_output = proc.stdout.strip() or proc.stderr.strip()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f'LLM call failed: {e}')
    try:
        parsed = json.loads(llm_output)
        return {"ok": True, "analysis": parsed}
    except Exception:
        return {"ok": True, "analysis_text": llm_output}

@app.get("/history")
def history():
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()
    cursor.execute('SELECT url, title, price, date FROM prices ORDER BY date DESC')
    history = cursor.fetchall()
    conn.close()
    return {"history": history}
