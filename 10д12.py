from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI(
    title="Первое приложение на FastAPI",
    description="Минимальное приложение: GET и POST роуты",
    version="1.0.0",
)

# Модель данных для POST-запроса (принимает данные)
class Message(BaseModel):
    text: str


# Роут GET — возвращает данные
@app.get("/")
def read_root():
    return {"message": "Привет! Это GET-роут FastAPI"}


@app.get("/items/{item_id}")
def read_item(item_id: int, q: str | None = None):
    return {"item_id": item_id, "q": q}


# Роут POST — принимает данные
@app.post("/echo")
def create_message(message: Message):
    return {
        "status": "ok",
        "received": message.text,
        "length": len(message.text),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
