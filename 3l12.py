import sqlite3
from functools import wraps
from flask import (
    Flask, g, request, session, redirect, url_for,
    render_template_string, abort, flash
)

app = Flask(__name__)
app.config['SECRET_KEY'] = 'dev-secret-key-change-me'
DATABASE = 'blog.db'


# =========================================================
# БАЗА ДАННЫХ (init_db)
# =========================================================
def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript("""
        DROP TABLE IF EXISTS likes;
        DROP TABLE IF EXISTS posts;
        DROP TABLE IF EXISTS users;

        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        );

        CREATE TABLE posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_id INTEGER NOT NULL,
            created TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            tags TEXT DEFAULT '',
            FOREIGN KEY (author_id) REFERENCES users (id) ON DELETE CASCADE
        );

        CREATE TABLE likes (
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            PRIMARY KEY (post_id, user_id),
            FOREIGN KEY (post_id) REFERENCES posts (id) ON DELETE CASCADE,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );
    """)
    # Тестовые пользователи (пароль в открытом виде — для учебного примера)
    db.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('admin', 'admin'))
    db.execute("INSERT INTO users (username, password) VALUES (?, ?)", ('student', 'student'))
    db.commit()
    db.close()


# =========================================================
# АВТОРИЗАЦИЯ (login_required, g.user)
# =========================================================
def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for('login'))
        return view(**kwargs)
    return wrapped_view


@app.before_request
def load_logged_in_user():
    user_id = session.get('user_id')
    if user_id is None:
        g.user = None
    else:
        g.user = get_db().execute(
            'SELECT * FROM users WHERE id = ?', (user_id,)
        ).fetchone()


# =========================================================
# ШАБЛОНЫ (Jinja2 строкой, чтобы всё было в одном файле)
# =========================================================
BASE_HTML = """
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="UTF-8">
<title>Flask Блог</title>
<style>
  body { font-family: Arial, sans-serif; max-width: 820px; margin: 20px auto; padding: 0 16px; background:#f6f7fb; }
  header { display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; }
  .post { background:#fff; border-radius:10px; padding:16px; margin-bottom:16px; box-shadow:0 2px 6px rgba(0,0,0,.08); }
  .meta { color:#666; font-size:.9em; margin:6px 0; }
  .tag { display:inline-block; background:#e8f0fe; color:#1a56db; padding:2px 8px; border-radius:12px; font-size:.8em; margin-right:4px; }
  form.inline { display:inline; }
  button { cursor:pointer; padding:6px 12px; border-radius:6px; border:1px solid #ccc; background:#fff; }
  button.like { border-color:#e11d48; color:#e11d48; }
  button.delete { border-color:#dc2626; color:#dc2626; }
  input[type=text], input[type=password], textarea { width:100%; padding:8px; margin:4px 0 12px; box-sizing:border-box; }
  a { color:#2563eb; text-decoration:none; }
</style>
</head>
<body>
<header>
  <h1><a href="{{ url_for('index') }}">Flask Блог</a></h1>
  <nav>
    {% if g.user %}
      <span>{{ g.user.username }}</span> |
      <a href="{{ url_for('user_profile', username=g.user.username) }}">Профиль</a> |
      <a href="{{ url_for('create_post') }}">Новый пост</a> |
      <a href="{{ url_for('logout') }}">Выйти</a>
    {% else %}
      <a href="{{ url_for('login') }}">Войти</a> | <a href="{{ url_for('register') }}">Регистрация</a>
    {% endif %}
  </nav>
</header>
{% for message in get_flashed_messages() %}
  <p style="color:#b91c1c">{{ message }}</p>
{% endfor %}
{% block content %}{% endblock %}
</body>
</html>
"""

INDEX_HTML = """
{% extends "base.html" %}
{% block content %}

<!-- 4. СОРТИРОВКА И ПОИСК -->
<form method="get" action="{{ url_for('index') }}" style="margin-bottom:16px;">
  <input type="text" name="q" placeholder="Поиск по заголовку..." value="{{ q }}">
  <select name="sort">
    <option value="new" {% if sort == 'new' %}selected{% endif %}>Сначала новые</option>
    <option value="old" {% if sort == 'old' %}selected{% endif %}>Сначала старые</option>
  </select>
  <button type="submit">Применить</button>
</form>

{% if q %}
  <p>🔍 Поиск: «{{ q }}» — найдено {{ posts|length }}</p>
{% endif %}

{% for post in posts %}
  <article class="post">
    <h2>{{ post.title }}</h2>
    <div class="meta">
      {{ post.author_name }} · {{ post.created }}
      {% if post.tags %}· теги: {% for t in post.tags.split(',') %}{% if t.strip() %}<span class="tag">{{ t.strip() }}</span>{% endif %}{% endfor %}{% endif %}
    </div>
    <p>{{ post.body }}</p>

    <!-- 1. ЛАЙКИ -->
    <form class="inline" method="post" action="{{ url_for('like_post', post_id=post.id) }}">
      <button class="like" type="submit">♥ Нравится ({{ post.likes_count }})</button>
    </form>

    <!-- 3. УДАЛЕНИЕ СВОИХ ПОСТОВ (только для автора) -->
    {% if g.user and post.author_id == g.user.id %}
      <form class="inline" method="post" action="{{ url_for('delete_post', post_id=post.id) }}">
        <button class="delete" type="submit">Удалить</button>
      </form>
    {% endif %}
  </article>
{% else %}
  <p>Постов пока нет.</p>
{% endfor %}
{% endblock %}
"""

LOGIN_HTML = """
{% extends "base.html" %}
{% block content %}
<h2>Вход</h2>
<form method="post">
  <label>Имя пользователя</label>
  <input type="text" name="username" required>
  <label>Пароль</label>
  <input type="password" name="password" required>
  <button type="submit">Войти</button>
</form>
<p>Нет аккаунта? <a href="{{ url_for('register') }}">Зарегистрироваться</a></p>
{% endblock %}
"""

REGISTER_HTML = """
{% extends "base.html" %}
{% block content %}
<h2>Регистрация</h2>
<form method="post">
  <label>Имя пользователя</label>
  <input type="text" name="username" required>
  <label>Пароль</label>
  <input type="password" name="password" required>
  <button type="submit">Зарегистрироваться</button>
</form>
{% endblock %}
"""

CREATE_POST_HTML = """
{% extends "base.html" %}
{% block content %}
<h2>Новый пост</h2>
<form method="post">
  <label>Заголовок</label>
  <input type="text" name="title" required>
  <label>Текст</label>
  <textarea name="body" rows="5" required></textarea>

  <!-- 2. ТЕГИ ПРИ СОЗДАНИИ ПОСТА -->
  <label>Теги (через запятую: python, flask)</label>
  <input type="text" name="tags" placeholder="python, flask">

  <button type="submit">Опубликовать</button>
</form>
{% endblock %}
"""

PROFILE_HTML = """
{% extends "base.html" %}
{% block content %}
<!-- 5. ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ -->
<h2>Профиль: {{ user.username }}</h2>
<p>Всего постов: {{ posts|length }}</p>
{% for post in posts %}
  <article class="post">
    <h2>{{ post.title }}</h2>
    <div class="meta">{{ post.created }} · лайков: {{ post.likes_count }}</div>
    <p>{{ post.body }}</p>
  </article>
{% else %}
  <p>У пользователя пока нет постов.</p>
{% endfor %}
{% endblock %}
"""


def render(template, **ctx):
    # Загружаем base.html в контекст для extends
    ctx.setdefault('g', g)
    return render_template_string(
        '{% include "base.html" %}' if template == BASE_HTML else template,
        base_template=BASE_HTML,
        **ctx
    )


# Проще: регистрируем шаблоны через встроенный диспетчер Jinja
from jinja2 import DictLoader
app.jinja_loader = DictLoader({
    'base.html': BASE_HTML,
    'index.html': INDEX_HTML,
    'login.html': LOGIN_HTML,
    'register.html': REGISTER_HTML,
    'create_post.html': CREATE_POST_HTML,
    'profile.html': PROFILE_HTML,
})


def render_template(name, **ctx):
    ctx.setdefault('g', g)
    return render_template_string(
        # Достаём исходник из DictLoader
        app.jinja_loader.mapping[name], **ctx
    )


# =========================================================
# РОУТЫ
# =========================================================
@app.route('/')
def index():
    # 4. Сортировка и поиск через query-параметры
    q = request.args.get('q', '').strip()
    sort = request.args.get('sort', 'new')

    order_sql = "ORDER BY p.created DESC" if sort != 'old' else "ORDER BY p.created ASC"

    sql = f"""
        SELECT p.*, u.username AS author_name,
               (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS likes_count
        FROM posts p
        JOIN users u ON p.author_id = u.id
        WHERE p.title LIKE ?
        {order_sql}
    """
    posts = get_db().execute(sql, (f'%{q}%',)).fetchall()
    return render_template('index.html', posts=posts, q=q, sort=sort)


# 1. ЛАЙКИ
@app.route('/like/<int:post_id>', methods=['POST'])
@login_required
def like_post(post_id):
    db = get_db()
    # INSERT OR IGNORE — повторный лайк не проходит
    db.execute(
        'INSERT OR IGNORE INTO likes (post_id, user_id) VALUES (?, ?)',
        (post_id, g.user['id'])
    )
    db.commit()
    return redirect(url_for('index'))


# 3. УДАЛЕНИЕ СВОИХ ПОСТОВ
@app.route('/delete/<int:post_id>', methods=['POST'])
@login_required
def delete_post(post_id):
    db = get_db()
    post = db.execute('SELECT * FROM posts WHERE id = ?', (post_id,)).fetchone()
    if post is None:
        abort(404)
    if post['author_id'] != g.user['id']:
        abort(403)
    db.execute('DELETE FROM posts WHERE id = ?', (post_id,))
    db.commit()
    return redirect(url_for('index'))


# 2. ТЕГИ ПРИ СОЗДАНИИ ПОСТА
@app.route('/create', methods=['GET', 'POST'])
@login_required
def create_post():
    if request.method == 'POST':
        title = request.form['title'].strip()
        body = request.form['body'].strip()
        raw_tags = request.form.get('tags', '')
        # split(",") + strip()
        tags_list = [t.strip() for t in raw_tags.split(',') if t.strip()]
        tags_str = ', '.join(tags_list)

        db = get_db()
        db.execute(
            'INSERT INTO posts (author_id, title, body, tags) VALUES (?, ?, ?, ?)',
            (g.user['id'], title, body, tags_str)
        )
        db.commit()
        return redirect(url_for('index'))
    return render_template('create_post.html')


# 5. ПРОФИЛЬ ПОЛЬЗОВАТЕЛЯ
@app.route('/user/<username>')
def user_profile(username):
    db = get_db()
    user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
    if user is None:
        abort(404)
    posts = db.execute("""
        SELECT p.*,
               (SELECT COUNT(*) FROM likes l WHERE l.post_id = p.id) AS likes_count
        FROM posts p
        WHERE p.author_id = ?
        ORDER BY p.created DESC
    """, (user['id'],)).fetchall()
    return render_template('profile.html', user=user, posts=posts)


# АВТОРИЗАЦИЯ
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = get_db().execute(
            'SELECT * FROM users WHERE username = ? AND password = ?',
            (username, password)
        ).fetchone()
        if user is None:
            flash('Неверный логин или пароль')
        else:
            session.clear()
            session['user_id'] = user['id']
            return redirect(url_for('index'))
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        password = request.form['password']
        db = get_db()
        try:
            db.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, password))
            db.commit()
        except sqlite3.IntegrityError:
            flash('Пользователь уже существует')
        else:
            return redirect(url_for('login'))
    return render_template('register.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))


# =========================================================
# ЗАПУСК
# =========================================================
if __name__ == '__main__':
    init_db()
    app.run(debug=True)
