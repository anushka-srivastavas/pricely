import asyncio
from bs4 import BeautifulSoup
import httpx
from playwright.async_api import async_playwright

async def fetch_via_playwright(url: str):
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        await page.goto(url, timeout=30000)
        await page.wait_for_load_state('networkidle')
        html = await page.content()
        await browser.close()
        return html

async def fetch_via_httpx(url: str):
    async with httpx.AsyncClient(timeout=20) as client:
        r = await client.get(url, follow_redirects=True)
        r.raise_for_status()
        return r.text

async def extract_text(html: str):
    soup = BeautifulSoup(html, 'html.parser')
    title = soup.title.string.strip() if soup.title and soup.title.string else ''
    price = ''
    for sel in ['.price', '#price', '[class*=price]', "meta[property='product:price:amount']"]:
        el = soup.select_one(sel)
        if el:
            price = el.get_text(strip=True)
            break
    paragraphs = [p.get_text(strip=True) for p in soup.find_all('p') if p.get_text(strip=True)]
    text = '\\n\\n'.join(paragraphs[:20])
    return {'title': title, 'price': price or 'unknown', 'text': text}

async def fetch_page_text(url: str):
    try:
        html = await fetch_via_httpx(url)
        parsed = await extract_text(html)
        if len(parsed.get('text', '')) < 50:
            raise Exception('Too little text')
        return parsed
    except Exception:
        html = await fetch_via_playwright(url)
        parsed = await extract_text(html)
        return parsed
