from fastapi import FastAPI, Request, Form
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
import httpx
import os
from typing import List, Dict

app = FastAPI(title="Генератор подарков")
templates = Jinja2Templates(directory="templates")

# Configuration - replace with your actual values
YANDEX_API_KEY = os.getenv("YANDEX_API_KEY", "AQVN0vjTNpka2Vq04t9FKhs_L6iJ5-Rltb9qrTPG")  # Use environment variables for security
CATALOG_ID = os.getenv("CATALOG_ID", "b1gmc24t59jts6c3uus8")


async def generate_gifts_with_yandexgpt(user_input: str) -> str:
    """Function to query YandexGPT API"""
    try:
        if not YANDEX_API_KEY or not CATALOG_ID:
            return "Ошибка: API ключи не настроены"

        url = "https://llm.api.cloud.yandex.net/foundationModels/v1/completion"
        headers = {
            "Authorization": f"Api-Key {YANDEX_API_KEY}",
            "x-folder-id": CATALOG_ID,
            "Content-Type": "application/json"
        }

        prompt = f"""
        Пользователь описывает свои предпочтения:
        {user_input}

        Сгенерируй 5-7 персонализированных подарков в СТРОГОМ формате:
        ### Название: [Название подарка]
        - Описание: [Подробное описание]
        - Категория: [Категория]
        - Ценовой диапазон: [бюджет/средний/премиум]
        - Почему подходит: [Обоснование]

        Требования:
        1. Весь ответ должен быть на русском языке
        2. Используй только указанный формат
        3. Будь креативным в предложениях
        4. Учитывай все предоставленные предпочтения
        """

        data = {
            "modelUri": f"gpt://{CATALOG_ID}/yandexgpt-lite/latest",
            "completionOptions": {
                "stream": False,
                "temperature": 0.7,
                "maxTokens": 3000
            },
            "messages": [
                {
                    "role": "system",
                    "text": "Ты помощник по подбору подарков. Всегда отвечай на русском языке."
                },
                {
                    "role": "user",
                    "text": prompt
                }
            ]
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, headers=headers, json=data)
            response.raise_for_status()
            result = response.json()
            return result["result"]["alternatives"][0]["message"]["text"]

    except httpx.HTTPStatusError as e:
        return f"Ошибка HTTP: {e.response.status_code} - {e.response.text}"
    except Exception as e:
        return f"Ошибка: {str(e)}"


def parse_gifts(raw_text: str) -> List[Dict]:
    """Parse GPT response into structured list"""
    gifts = []
    current = {}

    for line in raw_text.split('\n'):
        line = line.strip()
        if line.startswith("### Название:"):
            if current:
                gifts.append(current)
            current = {"title": line.split(":", 1)[1].strip()}
        elif line.startswith("- Описание:"):
            current["description"] = line.split(":", 1)[1].strip()
        elif line.startswith("- Категория:"):
            current["category"] = line.split(":", 1)[1].strip()
        elif line.startswith("- Ценовой диапазон:"):
            current["price"] = line.split(":", 1)[1].strip()
        elif line.startswith("- Почему подходит:"):
            current["reason"] = line.split(":", 1)[1].strip()

    if current:
        gifts.append(current)
    return gifts or [{"title": "Индивидуальный подарок", "description": raw_text}]


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    return templates.TemplateResponse("index.html", {
        "request": request,
        "config_ok": bool(YANDEX_API_KEY and CATALOG_ID)
    })


@app.post("/generate", response_class=HTMLResponse)
async def generate(
        request: Request,
        preferences: str = Form(...),
        tastes: str = Form(...),
        personality: str = Form(...)
):
    user_input = f"Предпочтения: {preferences}\nВкусы: {tastes}\nХарактер: {personality}"
    raw_gifts = await generate_gifts_with_yandexgpt(user_input)
    gifts = parse_gifts(raw_gifts)

    return templates.TemplateResponse("result.html", {
        "request": request,
        "input": user_input,
        "gifts": gifts,
        "is_error": not gifts or any(err in raw_gifts for err in ["Ошибка", "Error"])
    })


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8080)
