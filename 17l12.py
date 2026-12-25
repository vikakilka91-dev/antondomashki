from typing import List, Optional
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

app = FastAPI(title="Pydantic Models & Frontend HW")

# =========================================================
# 1. МОДЕЛИ PYDANTIC: Item и User (со списком items)
# =========================================================
class Item(BaseModel):
    id: int
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = None
    price: float = Field(..., gt=0)


class User(BaseModel):
    id: int
    username: str = Field(..., min_length=2, max_length=50)
    email: str
    items: List[Item] = Field(default_factory=list)


# =========================================================
# 2. IN-MEMORY "БАЗА" (как в туториале geeksforgeeks)
# =========================================================
users_db: List[User] = [
    User(
        id=1,
        username="Alice",
        email="alice@example.com",
        items=[
            Item(id=1, name="Laptop", description="MacBook Pro", price=1999.99),
            Item(id=2, name="Mouse", description="Wireless mouse", price=29.99),
        ],
    ),
    User(
        id=2,
        username="Bob",
        email="bob@example.com",
        items=[
            Item(id=3, name="Keyboard", description="Mechanical", price=89.50),
        ],
    ),
]


# =========================================================
# 3. CRUD ДЛЯ USER
# =========================================================
@app.get("/users", response_model=List[User])
def get_users():
    return users_db


@app.get("/users/{user_id}", response_model=User)
def get_user(user_id: int):
    for u in users_db:
        if u.id == user_id:
            return u
    raise HTTPException(status_code=404, detail="User not found")


@app.post("/users", response_model=User, status_code=201)
def create_user(user: User):
    if any(u.id == user.id for u in users_db):
        raise HTTPException(status_code=400, detail="User with this id already exists")
    users_db.append(user)
    return user


@app.put("/users/{user_id}", response_model=User)
def update_user(user_id: int, updated: User):
    for i, u in enumerate(users_db):
        if u.id == user_id:
            users_db[i] = updated
            return updated
    raise HTTPException(status_code=404, detail="User not found")


@app.delete("/users/{user_id}")
def delete_user(user_id: int):
    for i, u in enumerate(users_db):
        if u.id == user_id:
            users_db.pop(i)
            return {"message": "User deleted"}
    raise HTTPException(status_code=404, detail="User not found")


@app.post("/users/{user_id}/items", response_model=Item, status_code=201)
def add_item(user_id: int, item: Item):
    for u in users_db:
        if u.id == user_id:
            u.items.append(item)
            return item
    raise HTTPException(status_code=404, detail="User not found")


# =========================================================
# 4. ФРОНТЕНД (Jinja2) — HTML-шаблон и стили встроены в код
# =========================================================
INDEX_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <title>Пользователи и предметы</title>
    <style>
        body { font-family: Arial, sans-serif; background: #f5f5f5; margin: 0; padding: 24px; }
        h1 { color: #222; }
        .user-card { background: #fff; border-radius: 10px; padding: 16px 20px;
                     margin-bottom: 16px; box-shadow: 0 2px 6px rgba(0,0,0,0.08); }
        .items-list { list-style: none; padding-left: 0; }
        .item { padding: 6px 10px; margin-bottom: 6px; background: #f0f4ff; border-radius: 6px; }
        .desc { color: #666; font-size: 0.9em; }
    </style>
</head>
<body>
    <h1>Пользователи и их предметы</h1>

    {% for user in users %}
        <section class="user-card">
            <h2>{{ user.username }}</h2>
            <p>Email: {{ user.email }}</p>

            <h3>Предметы:</h3>
            {% if user.items %}
                <ul class="items-list">
                    {# Цикл for по предметам пользователя #}
                    {% for item in user.items %}
                        <li class="item">
                            <strong>{{ item.name }}</strong> — {{ item.price }} ₽
                            {% if item.description %}
                                <span class="desc">({{ item.description }})</span>
                            {% endif %}
                        </li>
                    {% endfor %}
                </ul>
            {% else %}
                <p>Предметов пока нет.</p>
            {% endif %}
        </section>
    {% endfor %}
</body>
</html>
"""

# Jinja2Templates требует директорию, но мы передаём готовую строку через Template
from jinja2 import Template
template = Template(INDEX_HTML)


@app.get("/", response_class=HTMLResponse)
def index():
    return template.render(users=users_db)


@app.get("/users/{user_id}/page", response_class=HTMLResponse)
def user_page(user_id: int):
    for u in users_db:
        if u.id == user_id:
            return template.render(users=[u])
    raise HTTPException(status_code=404, detail="User not found")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)
