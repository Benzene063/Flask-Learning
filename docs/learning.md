# 🧠 Learning Notes & Framework Mechanics

Topic-organized reference for the core concepts, patterns, and **under-the-hood mechanics** in this Flask project.

---

## 📑 Index
1. [Architecture, Startup & Context](#1-architecture-startup--context)
2. [Routing, Responses & Dynamic URLs](#2-routing-responses--dynamic-urls)
3. [Jinja2, Templates & Static Assets](#3-jinja2-templates--static-assets)
4. [Forms, Validation & CSRF (`Flask-WTF`)](#4-forms-validation--csrf-flask-wtf)
5. [SQLAlchemy 2.0 Models, Sessions & Queries](#5-sqlalchemy-20-models-sessions--queries)
6. [Migrations (`Flask-Migrate` / `Alembic`)](#6-migrations-flask-migrate--alembic)
7. [Auth, Sessions, Cookies & Security](#7-auth-sessions-cookies--security)
8. [Error Handling & Logging](#8-error-handling--logging)
9. [Tooling, Environment & Debugging](#9-tooling-environment--debugging)
10. [Design Thinking & Black-Box Method](#10-design-thinking--black-box-method)

---

## 1. Architecture, Startup & Context

### Package Layout (`app/` vs. Project Root)
Ask: *"Is this something Flask imports and executes?"*
- **Yes → `app/`:** `__init__.py`, `routes.py`, `models.py`, `forms.py`, `errors.py`, `templates/`, `static/`.
- **No → project root:** `run.py` (entry point), `config.py`, `.flaskenv`, `requirements.txt`, `.gitignore`, `.py_venv/`.
- **Role of `routes.py`:** thin traffic controller — accept the request, delegate data/validation to `models.py` and `forms.py`, and return a response (`render_template`, `redirect`, or JSON).

### Why `python app/__init__.py` Crashes
- Running a Python file directly sets `sys.path[0]` to **that file's directory** (`Sandbox/app/`), not the project root (`Sandbox/`).
- When `__init__.py` runs `from app import routes`, Python searches for `Sandbox/app/app` and fails with `ModuleNotFoundError: No module named 'app'`.
- **Rule:** Never run `__init__.py` directly when it uses package-level imports. Always start from `python run.py` or `flask run` in the project root.

### `__name__`, Entry Guard & `Flask(__name__)`
- `__name__` is always a module's **own identity** — never who imported it.

| File (during `python run.py`) | `__name__` | Why |
| :--- | :--- | :--- |
| `run.py` | `"__main__"` | Executed directly from the terminal |
| `app/__init__.py` | `"app"` | Its own package name |
| `app/routes.py` | `"app.routes"` | Its own dotted module path |

- `if __name__ == "__main__": app.run(debug=True)` ensures importing `run.py` elsewhere won't accidentally start the dev server.
- `Flask(__name__)` receives `"app"`, so Flask resolves `app/templates/` and `app/static/` relative to that package folder.
- Flask's CLI auto-discovers variables named `app` or `application` (renaming it `server` forces `flask --app app:server run`).

### Circular Imports & Python's `sys.modules` Cache
- `from app import routes, models, errors` sits at the **bottom** of `app/__init__.py` on purpose. Linters flag `E402` (import not at top) and `F401` (unused) because they miss `@app.route` / `@app.errorhandler` registration side effects — both are expected here.
- **Why it doesn't recurse infinitely:**
  1. `run.py` runs `from app import app` → Python inserts a live `sys.modules['app'] = {}` entry and starts executing `app/__init__.py`.
  2. `app = Flask(__name__)` and `db = SQLAlchemy(app)` populate `sys.modules['app']`.
  3. Importing `routes, models, errors` pauses `__init__.py`; when `routes.py` runs `from app import app`, Python returns the cached live `app` object and registers every decorator (`@app.route`, `@app.errorhandler`).
  4. Control returns to `__init__.py`, which finishes before handing control back to `run.py`.
- **If moved/deleted:** *above* `app = Flask(__name__)` → `ImportError` (partially initialized module); omitted → zero routes registered (`404` everywhere).

### Blueprints & Application Factory (For Larger Apps)
- Define routes on an independent `Blueprint` instead of importing `app`, then register inside `create_app()`:
  ```python
  # app/routes.py
  main_bp = Blueprint('main', __name__)

  @main_bp.route('/')
  def index():
      return render_template('index.html')

  # app/__init__.py
  def create_app():
      app = Flask(__name__)
      app.register_blueprint(main_bp)
      return app
  ```
- Eliminates circular imports and `E402`/`F401` warnings cleanly once an app splits across multiple modules (`auth`, `blog`, `api`). Unnecessary boilerplate while the app is small.

### Configuration (`config.py`) & Dynamic Root Paths
```python
import os

basedir = os.path.abspath(os.path.dirname(__file__))

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'you-will-never-guess'
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'app.db')
    MAIL_SERVER = os.environ.get('MAIL_SERVER')
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 25)
    MAIL_USE_TLS = os.environ.get('MAIL_USE_TLS') is not None
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD')
    ADMINS = ['admin@example.com']  # avoid hardcoding personal emails in public repos
```
- `__file__` → current script path (`config.py`); `dirname()` → `C:\Developer\Sandbox`; `abspath()` → normalized OS path.
- Anchors `app.db` dynamically regardless of which working directory runs Flask commands.
- **Env var type rules:** `os.environ.get(...)` always returns `str | None` — cast numeric values like `MAIL_PORT` with `int(... or 25)`, and convert presence flags like `MAIL_USE_TLS` with `is not None` (any non-unset value enables TLS).
- **Key trap:** Flask-SQLAlchemy looks specifically for `SQLALCHEMY_DATABASE_URI` (**not** `_URL`, which is silently ignored).
- Loaded in `app/__init__.py` via `app.config.from_object(Config)`.

### Starting the Server (`python run.py` vs. `flask run`) & `.flaskenv`
| | `python run.py` | `flask run` |
| :--- | :--- | :--- |
| Needs `FLASK_APP`? | No (file is specified directly) | Yes (CLI reads `os.environ` / `.flaskenv`) |
| Debug mode | `app.run(debug=True)` | `FLASK_DEBUG=1` |

- Environment variables are temporary per-terminal key/value pairs (lost when the terminal closes):
  ```powershell
  $env:FLASK_APP = "run.py"          # PowerShell (use `export` on macOS/Linux)
  .\.py_venv\Scripts\Activate.ps1    # Activate venv
  ```
- **Avoid repeating exports** with `.flaskenv` in the project root (auto-loaded when `python-dotenv` is installed):
  ```env
  FLASK_APP=run.py
  FLASK_DEBUG=1
  ```
- Useful CLI commands (require `FLASK_APP`): `flask routes`, `flask shell`, `flask db ...`.

### Startup vs. Per-Request Lifecycle
- **Startup (runs once):** `app = Flask(__name__)` creates an empty routing table → importing `routes.py` registers `@app.route(...)` decorators → Werkzeug listens on port `5000`. **No view function has run yet.**
- **Per click (e.g., `GET /about`):**
  1. Werkzeug parses the HTTP request; Flask pushes **app** and request contexts.
  2. `@app.before_request` hooks run, then Flask matches `/about` and calls `about()`.
  3. `render_template()` builds the HTML → Flask returns `200 OK` and pops contexts.
  4. Browser sees `<link rel="stylesheet" href="/static/main.css">` and fires a separate HTTP request — Flask serves `app/static/main.css` directly (no view function runs).

### Application Context (`current_app`), `flask shell` & `@app.before_request`
- Extensions like `db` don't take `app` on every call (`db.session.commit()`). They look up the active **`current_app` proxy slot** in thread/context-local storage to read config like `SQLALCHEMY_DATABASE_URI`.
- Flask pushes/pops that slot automatically on every HTTP request (preventing state leaks across requests/threads).
- **Outside a request**, `current_app` is empty → `RuntimeError: Working outside of application context.`
  - Never leave a bare `render_template(...)` at module top level — it executes at import time before any request exists.
  - Standalone scripts (e.g. `seed.py`): wrap in `with app.app_context(): ...` (auto-pops on exit).
  - Long-lived sessions / notebooks: `ctx = app.app_context(); ctx.push()`.
- **`flask shell`:** standard Python REPL (`>>>`) with app context already pushed + symbols pre-imported from `@app.shell_context_processor` in `run.py` (lives in `run.py` to keep `app/` clean and avoid circular imports):
  ```python
  @app.shell_context_processor
  def make_shell_context():
      return {'sa': sa, 'so': so, 'db': db, 'User': User, 'Post': Post}
  ```
- **Working with DB outside `flask shell`:** web routes/forms (`/register`), a `seed.py` script using `with app.app_context():`, or a GUI viewer (Section [6](#6-migrations-flask-migrate--alembic)).
- **`@app.before_request`:** runs before each matched view inside active app/request contexts and after cookies are readable.
  ```python
  @app.before_request
  def before_request():
      if current_user.is_authenticated:
          current_user.last_seen = datetime.now(timezone.utc)
          db.session.commit()
  ```
  - No `db.session.add()` needed — loading `current_user` puts it in the Identity Map (`persistent`), so mutating marks it dirty.
  - **Caveat:** runs on *every* Flask-handled request (including `/static/*`), causing a DB write each time.

---

## 2. Routing, Responses & Dynamic URLs

### Decorators & HTTP Methods
- `@app.route(...)` is a 3-tier decorator factory: registers the view in Flask's routing map and returns the function untouched (doesn't wrap execution).
  - **Custom wrapper decorator trap:** if you stack a custom wrapper decorator *beneath* `@app.route`, you **must** add `@functools.wraps(func)` — otherwise multiple routes share `__name__ == 'wrapper'` and crash with `AssertionError: View function mapping is overwriting an existing endpoint function`.
- **HTTP methods:** routes accept only `GET` (plus implicit `HEAD`/`OPTIONS`) by default.
  - Submitting `<form method="POST">` to `@app.route('/login')` without `methods=['GET', 'POST']` returns `405 Method Not Allowed`.
  - Read raw form fields via `request.form.get('field')` (or use `Flask-WTF`, Section [4](#4-forms-validation--csrf-flask-wtf)).
- **View function gotchas:** view names must be unique across `@app.route` handlers, every branch must `return` a response, and `render_template('file.html', ...)` takes a template filename (never `url_for('file.html')`).

### Dynamic URLs & `url_for()`
```python
@app.route('/user/<username>')
@login_required
def user(username):
    ...
```
```html
<a href="{{ url_for('user', username=current_user.username) }}">Profile</a>
<link rel="stylesheet" href="{{ url_for('static', filename='main.css') }}">
```
- **Werkzeug converters:** bare `<username>` defaults to `string` (matches any text **except `/`**). Use `<int:id>` for integers, or `<path:subpath>` to allow slashes.
- **Endpoint = Python function name** (not template filename, not URL path — `href="/index.html"` returns `404`).
- Matching kwargs fill URL placeholders (URL-encoded automatically); extra kwargs become `?key=value` query params.
- If `@app.route('/')` moves to `@app.route('/home')`, every `url_for('index')` updates automatically.
- **Fail-loud `BuildError` vs. silent `404`:** calling `url_for('missing')` crashes immediately at render time (500 `werkzeug.routing.exceptions.BuildError`) instead of shipping a dead `<a href="...">` link.

### Quick Route Smoke Test (No Browser)
```python
from app import app
client = app.test_client()
assert client.get('/').status_code == 200
assert client.get('/login').status_code == 200
```

---

## 3. Jinja2, Templates & Static Assets

### Folders & Static Assets
- `app/templates/` → Jinja2 HTML files loaded by `render_template(...)`.
- `app/static/` → CSS, JS, images, and fonts served untouched (bypassing view functions).
- Always link CSS via `url_for('static', filename='main.css')` — browsers only understand URLs, never local paths like `app/static/main.css`.

### Delimiters & Comment Rules
| Syntax | Role | Appears in Sent HTML? | Example / Gotcha |
| :--- | :--- | :--- | :--- |
| `{{ ... }}` | Output / expression (*talking*) | Yes (printed value) | `{{ user.username }}`, `{{ form.hidden_tag() }}` |
| `{% ... %}` | Logic / statement (*working*) | No | `{% if %}`, `{% for %}`, `{% extends %}`, `{% block %}` |
| `{# ... #}` | Jinja2 comment | No (stripped server-side) | Safe for dev notes — invisible in View Source |
| `{%- ... -%}` | Whitespace trim | No | Also works as `{{- ... -}}` / `{#- ... -#}` |
| `<!-- ... -->` | HTML comment | Yes (View Source) | **Jinja still executes tags inside it!** |
| `/* ... */` | CSS / JS comment | Yes | **Renders as literal visible text in HTML!** |

### Default `jinja2.Undefined` Matrix (Jinja2 3.1.6)
Flask uses default `jinja2.Undefined` (not `StrictUndefined`), so behavior depends on the **operation**:

| Template Expression | When Missing / Undefined | Result |
| :--- | :--- | :--- |
| `{{ x }}` | Top-level `x` not passed | `''` (silent) |
| `{% for p in posts %}` | `posts` not passed | Iterates **0 times** (silent) |
| `{{ user.bio }}` | `user` dict passed, `'bio'` missing | `''` (silent) |
| `{{ x.bio }}` | Top-level `x` not passed | Raises `UndefinedError: 'x' is undefined` |

- Pass explicit empty defaults (e.g., `posts=[]`) to keep the route → template contract clear if `StrictUndefined` is ever enabled. Extra unused kwargs passed to `render_template()` are silently ignored.

### Template Inheritance & Partials
```html
<!-- base.html: shared shell + fallback slot defaults -->
<title>{% block title %}FlaskApp{% endblock %}</title>
{% block content %}{% endblock %}

<!-- index.html: overrides only its own slots -->
{% extends "base.html" %}
{% block content %}
    {% for post in posts %}
        {% include '_post.html' %}
    {% endfor %}
{% endblock %}
```
- `block` is a required Jinja2 keyword (`{% title %}` raises `TemplateSyntaxError: unknown tag 'title'`).
- Slot names match strictly by exact string — a typo (`{% block conten %}`) raises **no error** and silently falls back to the parent block!
- **Partials (`_post.html`):** leading underscore signals a reusable fragment, not a full page. `{% include '_post.html' %}` shares the caller's loop/template scope automatically (reads `post` with no extra arguments).
- Flask-Login automatically injects `current_user` into every Jinja template context.

### Useful Jinja2 Tools & Data Shape Rule
- **Dot notation on dicts:** `{{ post.author.username }}` checks object attributes first, then falls back to key lookup (`obj['key']`).
- **Uniform schema rule:** when looping a list of dicts, every dict must share identical key names (`[{'name': ..., 'desc': ...}, ...]`), not per-item keys (`{'one': ...}`, `{'two': ...}`).
- **Filters (`|`):**
  ```html
  {{ user.username | upper }}             {# AMIT #}
  {{ bio | truncate(50) }}                {# cuts at 50 chars... #}
  {{ price | round(2) }}                  {# 9.99 #}
  {{ bio | default("No bio yet", true) }} {# `true` catches None / "" — not just undefined! #}
  ```
- **Loop variable & local vars:** `loop.index` (1-based), `loop.first`, `loop.last`; `{% set greeting = "Hi " + user.username %}`.

### Common Jinja2 Syntax Bugs
| Broken | What Goes Wrong | Fix |
| :--- | :--- | :--- |
| `{% extend base.html %}` | Missing `s` + unquoted filename (`base['html']` → `UndefinedError`) | `{% extends "base.html" %}` |
| `{% form.hidden_tag() %}` | `TemplateSyntaxError: unknown tag 'form'` (expression in statement tag) | `{{ form.hidden_tag() }}` |
| `{{ form.password.(size=32) }}` | Stray dot before `(` (`TemplateSyntaxError`) | `{{ form.password(size=32) }}` |
| `{{ from.remember_me.label }}` | `from` parses as undefined var (not keyword!) → `UndefinedError` on `.label` | `{{ form.remember_me.label }}` |
| Unclosed `{% for %}` | `TemplateSyntaxError` at `{% endblock %}` | Add `{% endfor %}` |

---

## 4. Forms, Validation & CSRF (`Flask-WTF`)

### Form Classes & Field API
- **Package split:** `wtforms` provides the field classes (`StringField`, `PasswordField`, etc.) and validators; `flask_wtf` (`FlaskForm`) adapts them to Flask with class-based web forms and automatic CSRF protection.
```python
class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Sign In')
```
```html
<form action="" method="post" novalidate>
    {{ form.hidden_tag() }}
    <p>
        {{ form.username.label }}<br>
        {{ form.username(size=32) }}
        {% for error in form.username.errors %}
            <span style="color: red;">[{{ error }}]</span>
        {% endfor %}
    </p>
    <p>{{ form.submit() }}</p>
</form>
```
- **Calling vs. attributes vs. data:**
  - `form.username(size=32)` → calls `Field.__call__(**kwargs)` to render `<input ... size="32">` (use `cols=`/`rows=` for `TextAreaField`).
  - `form.username.label` → returns `Label` object (`<label for="...">`, no `()`).
  - `form.username.data` → parsed Python value in `routes.py` (`str`, `bool`, etc.).
- **Cross-file contract:** the class attribute name in `forms.py` is what templates and routes must match (`remember_me`); keep human display text separate (`'Remember Me'`).
- `action=""` posts back to the current URL; `novalidate` disables native browser popups so WTForms handles validation consistently server-side.

### CSRF Protection (`{{ form.hidden_tag() }}`)
- Requires `SECRET_KEY` in `Config` (raises `RuntimeError` without it; signed with `itsdangerous`).
- **The threat:** a malicious site can auto-submit a hidden `POST` form to `mysite.com` — browsers **automatically attach `mysite.com`'s cookies**, forging the action.
- **4-step handshake:**
  1. On `GET`, Flask-WTF generates a session-bound token signed with `SECRET_KEY`.
  2. `{{ form.hidden_tag() }}` embeds it as `<input id="csrf_token" name="csrf_token" type="hidden" ...>` (plus any other hidden fields).
  3. On `POST`, the browser submits inputs alongside `csrf_token`.
  4. `form.validate_on_submit()` verifies the token; the **Same-Origin Policy** stops other sites from reading or guessing it.

### Validation, Custom Validators & Control Flow
- `form.validate_on_submit()` = `self.is_submitted() and self.validate()`. Always `False` on `GET` (or when any validator / CSRF check fails).
- **Stock validators:** `DataRequired()`, `Email()`, `EqualTo('password')`, `Length(min=0, max=140)` (mirror DB column limits like `sa.String(140)`).
- **Custom validators (`validate_<field_name>`):** WTForms automatically discovers and runs any `validate_<field_name>(self, field)` method on the form class:
  ```python
  def validate_username(self, username):
      user = db.session.scalar(sa.select(User).where(User.username == username.data))
      if user is not None:
          raise ValidationError('Please use a different username.')
  ```
  - Raising `ValidationError('...')` appends the message to `form.<field>.errors`.
  - **Why in `forms.py` instead of `routes.py`:** (1) separation of concerns, (2) field-specific inline errors instead of page-level `flash()`, (3) reusable across routes.
  - Password complexity rules belong on **registration / password reset**, not **login**.
- **Early-`return` trap (don't fall through):**
  ```python
  # ❌ Missing `return` flashes error AND still redirects to /index
  if not valid:
      flash('Invalid.')
  return redirect(url_for('index'))

  # ✅ Return immediately on failure branch
  if not valid:
      flash('Invalid.')
      return redirect(url_for('login'))
  return redirect(url_for('index'))
  ```
- **Edit-form uniqueness (`EditProfileForm`):** accept `original_username` in `__init__` so users can save unchanged usernames while still blocking duplicates owned by someone else (avoids an unhandled `sqlalchemy.exc.IntegrityError` / `500`):
  ```python
  class EditProfileForm(FlaskForm):
      username = StringField('Username', validators=[DataRequired()])
      about_me = TextAreaField('About me', validators=[Length(min=0, max=140)])
      submit = SubmitField('Submit')

      def __init__(self, original_username, *args, **kwargs):
          super().__init__(*args, **kwargs)   # must initialize FlaskForm/WTForms first
          self.original_username = original_username

      def validate_username(self, username):
          if username.data != self.original_username:
              user = db.session.scalar(sa.select(User).where(
                  User.username == username.data
              ))
              if user is not None:
                  raise ValidationError('Please use a different username.')
  ```
  - Instantiate as `form = EditProfileForm(current_user.username)`. `*args, **kwargs` forwards Flask-WTF arguments (`formdata`, `obj`) to `super().__init__`.
  - The DB `UNIQUE` constraint remains the final guard against concurrent duplicate submissions.

### Post/Redirect/Get (PRG) & 3-Way Edit Branch
```python
@app.route('/edit_profile', methods=['GET', 'POST'])
@login_required
def edit_profile():
    form = EditProfileForm()
    if form.validate_on_submit():                 # 1. Valid POST: save, flash, redirect (PRG)
        current_user.username = form.username.data
        current_user.about_me = form.about_me.data
        db.session.commit()
        flash('Your changes have been saved.')
        return redirect(url_for('edit_profile'))
    elif request.method == 'GET':                 # 2. Initial GET: prefill from DB
        form.username.data = current_user.username
        form.about_me.data = current_user.about_me
    return render_template('edit_profile.html', title='Edit Profile', form=form)
    # 3. Invalid POST falls through: preserves user's typed input + form.<field>.errors
```
- PRG prevents *"Confirm Form Resubmission"* and duplicate `POST` writes on refresh.
- `flash()` stores one-time banners inside the signed `session` cookie so they survive redirects.

### Form Inheritance & Multi-Role Registration
- **Reuse shared fields via inheritance:** put common fields (`name`, `email`, `password`, `validate_email`, `submit`) in `BaseRegistrationForm(FlaskForm)` and subclass `StudentRegistrationForm(BaseRegistrationForm)` / `TeacherRegistrationForm(BaseRegistrationForm)` (don't repeat `FlaskForm` in child bases).
- **Let the route own `role`:** use separate routes (`/register/student`, `/register/teacher`) that hardcode `role="student"` / `role="teacher"` instead of accepting a free-text `role` field from the user (prevents typos and role spoofing).
- **Hidden `DataRequired()` trap:** removing a field from HTML without removing it from the form class leaves `DataRequired()` active, causing `validate_on_submit()` to fail silently on every submit.
- **Match field types to DB columns:** use `IntegerField` for `int` columns (`grade`, `salary`) so WTForms validates numbers and avoids `int(str | None)` typing errors.
- **Validator execution trap:** `sa.select(User).where(...)` only builds a `Select` object (always truthy) — execute it with `db.session.scalar(...)` and check the returned `user` variable, not the `User` class (Section [5](#5-sqlalchemy-20-models-sessions--queries)).

---

## 5. SQLAlchemy 2.0 Models, Sessions & Queries

### Declarative Columns, Defaults & Relationships
```python
class User(UserMixin, db.Model):
    id: so.Mapped[int] = so.mapped_column(primary_key=True)
    username: so.Mapped[str] = so.mapped_column(sa.String(64), index=True, unique=True)
    email: so.Mapped[str] = so.mapped_column(sa.String(120), index=True, unique=True)
    password_hash: so.Mapped[Optional[str]] = so.mapped_column(sa.String(256))
    posts: so.WriteOnlyMapped['Post'] = so.relationship(back_populates='author')

class Post(db.Model):
    id: so.Mapped[int] = so.mapped_column(primary_key=True)
    body: so.Mapped[str] = so.mapped_column(sa.String(140))
    timestamp: so.Mapped[datetime] = so.mapped_column(
        index=True, default=lambda: datetime.now(timezone.utc)
    )
    user_id: so.Mapped[int] = so.mapped_column(sa.ForeignKey(User.id), index=True)
    author: so.Mapped[User] = so.relationship(back_populates='posts')
```
- **Typing rule:** left side of `=` must use `so.Mapped[...]` (scalar / single related object) or `so.WriteOnlyMapped[...]` (write-only collection).
- **`so.mapped_column(...)`:** defines physical table constraints (`primary_key`, `unique`, `sa.ForeignKey`, `index=True` → sorted B-Tree lookup for fast filtering/sorting).
- **Type annotation controls DDL:** `Optional[datetime]` generates `sa.DateTime()`. Using `Optional[str]` stores text instead and breaks `.strftime()`.
- **Dynamic defaults need `lambda:`:** writing `default=datetime.now(timezone.utc)` evaluates **once at import time** and freezes that boot timestamp on every future row. Passing a callable runs fresh per row.
  - Store universal `timezone.utc`; localize only on display.
  - Model `default` is a DB fallback allowing programmatic overrides (backdating/migrations) — block user spoofing by omitting the field from forms/routes.
- **Auto table naming:** `PascalCase` → `snake_case` (`User` → `user`, `AddressAndPhone` → `address_and_phone`). Override with `__tablename__ = 'users'`.
- **Relationships (`so.relationship`):**
  - Creates **zero** DB columns — provides a Python bridge expecting model instances (`Post(body='...', author=current_user)`), not raw IDs/strings.
  - `back_populates` keeps both sides synced in memory.
  - `WriteOnlyMapped['Post']` (class annotation) gives a runtime `WriteOnlyCollection` on `user.posts` — avoids loading huge collections into RAM, exposing `.add(p)` and pre-filtered `.select()`.

### `__repr__` Rules & Security
| Where | Python Calls |
| :--- | :--- |
| `print(u)` / `str(u)` | `__str__` first; falls back to `__repr__` if undefined |
| Collections (`[u1, u2]`) | **Always `__repr__`** on elements (ignores `__str__`!) |
| `flask shell` / debuggers / tracebacks | **Always `__repr__`** |

- Convention: `return f'<User {self.username}>'`.
- **Never include `password_hash`:** loggers, tracebacks, and crash reporters (Sentry/Datadog) dump `__repr__` into logs and clutter output.
- **Traps in `models.py`:** don't leave top-level test code (runs on every app import), and note that reading an unassigned non-nullable column on an uncommitted instance raises `AttributeError`.

### Session Lifecycle (Unit of Work) & Dirty Tracking
- **Staging buckets:** `session.new` (`INSERT`), `session.dirty` (`UPDATE`), `session.deleted` (`DELETE`). Reads execute immediately and never enter `session.new`.
- **Autoflush:** running a `SELECT` with pending `session.new` rows flushes them into SQLite's temporary in-memory transaction buffer so the query sees uncommitted rows and generated `id`s.
- **Rollback vs. Commit:** `rollback()` discards that temporary buffer in microseconds (no disk write occurred). `commit()` permanently writes to `app.db`.
- **Dirty tracking:** objects loaded via `db.session.get(...)` sit in the per-request **Identity Map** (`persistent`). Mutating an attribute queues an `UPDATE` on `commit()` automatically — no `db.session.add()` needed.

### Query API & Legacy 1.x vs. Modern 2.0
- `sa.select(...)` only **constructs** the SQL statement; `db.session.scalar()` / `scalars()` **executes** it.
- **`ScalarResult` stream consumers** (avoids loading huge result sets into RAM unnecessarily):
  - `.all()` → full Python list `[...]`
  - `.first()` → first object or `None`
  - `.one()` → strictly 1 row (raises `NoResultFound` / `MultipleResultsFound` otherwise)
  - `for item in result:` → constant-memory streaming cursor

| Need | SQLAlchemy 2.0 Call | Notes |
| :--- | :--- | :--- |
| Primary-key lookup | `db.session.get(User, int(id))` | Checks Identity Map RAM first (0 ms); returns `None` if missing |
| Single row (unique col) | `db.session.scalar(sa.select(User).where(User.username == x))` | Returns `User` or `None` directly |
| Single row or HTTP 404 | `db.first_or_404(sa.select(User).where(User.username == x))` | Calls `abort(404)` if `None` |
| Related rows | `db.session.scalars(u.posts.select().order_by(Post.timestamp.desc())).all()` | Pre-filtered `WHERE post.user_id = u.id` (takes no arg!) |
| Pattern / sort | `sa.select(User).where(User.username.like('s%')).order_by(User.username.desc())` | `%` is SQL wildcard |

| Operation | Legacy (1.x) | Modern (2.0) |
| :--- | :--- | :--- |
| Get all | `User.query.all()` | `db.session.scalars(sa.select(User)).all()` |
| Filter one | `User.query.filter_by(username='john').first()` | `db.session.scalars(sa.select(User).where(User.username == 'john')).first()` |
| Related rows | `u.posts` / `u.posts.all()` | `db.session.scalars(u.posts.select()).all()` |

- **Why 2.0 replaced `Model.query`:** models stay pure data containers (all I/O goes through `db.session`), explicit SQL syntax (`select`/`where`/`order_by`), and clean typing with `so.Mapped`.

### One-to-One Profiles vs. Inheritance & Relationship Mechanics
- **Composition (3 tables: `User` + `TeacherProfile` + `StudentProfile`) vs. Inheritance:**
  - Keeps `User` as the single auth identity even if every user is a Student or Teacher:
    1. **Zero duplicated columns / no `NULL` clutter:** shared fields (`name`, `email`, `password_hash`, `role`) live *only* on `user`; profile tables hold role-specific columns and read shared ones via `profile.user.name`.
    2. **No `Flask-Login` ID collisions:** separate `student.id=1` and `teacher.id=1` would make cookie `"_user_id": "1"` ambiguous; `load_user` always queries `User`.
    3. **Global email uniqueness & easy expansion:** one `UNIQUE(email)` blocks cross-role duplicates, one `/login` handles everyone, and new roles (`Admin`, `Parent`) just add a profile table.
  - **Don't inherit `(db.Model, User)`:** `User` already inherits `db.Model`, so putting `db.Model` first causes an MRO `TypeError`.
  - **If using Single Table Inheritance (`class Teacher(User):`, no `__tablename__`):** make subclass columns `Optional[...]` and add `__mapper_args__` (`polymorphic_on` / `polymorphic_identity`), else inserts hit `NOT NULL` errors and `load_user` returns plain `User`.
- **Foreign Key (DB) vs. `so.relationship` (Python ORM):**
  ```python
  class User(UserMixin, db.Model):
      id: so.Mapped[int] = so.mapped_column(primary_key=True)
      teacher_profile: so.Mapped[Optional["TeacherProfile"]] = so.relationship(
          back_populates="user", uselist=False, cascade="all, delete-orphan"
      )

  class TeacherProfile(db.Model):
      id: so.Mapped[int] = so.mapped_column(primary_key=True)
      user_id: so.Mapped[int] = so.mapped_column(sa.ForeignKey("user.id"), unique=True, nullable=False)
      user: so.Mapped["User"] = so.relationship(back_populates="teacher_profile")
  ```
  - **DB foreign key:** `sa.ForeignKey("user.id")` creates the SQL constraint; `unique=True` enforces **1:1** instead of 1:many; `flask db migrate` + `upgrade` apply it to `app.db`.
  - **Quoted forward refs (`"TeacherProfile"`):** needed whenever the target class is defined *below* the current class (avoids `NameError`).
  - **`back_populates="..."`:** names the **Python attribute on the other class** (`TeacherProfile.user`), not the SQL table name. Links both sides so `u.teacher_profile = tp` syncs `tp.user` in RAM.
  - **`uselist=False`:** holds a single scalar (`TeacherProfile | None`) instead of a list.
  - **`cascade="all, delete-orphan"`:** deleting a `User` deletes its profile; `all` includes `save-update`, so `user.student_profile = student` → `db.session.add(user)` → `commit()` inserts both rows and fills `student.user_id` atomically.
  - **`__repr__` across linked tables:** pull `User` fields from `self.user` (`self.user.name`, `self.user.role`) and profile fields from `self`.

---

## 6. Migrations (`Flask-Migrate` / `Alembic`)

### Model Auto-Discovery Chain (`db.metadata`)
```text
flask db migrate
   │
   ▼
.flaskenv  ───>  FLASK_APP=run.py
   │
   ▼
app/__init__.py
   ├──> config.py ──────────────> SQLALCHEMY_DATABASE_URI (finds app.db)
   ├──> db = SQLAlchemy(app) ───> Creates engine & empty db.metadata registry
   └──> from app import models ──> Registers every db.Model subclass into db.metadata
   │
   ▼
migrations/env.py (Alembic)
   Compares db.metadata (in RAM)  <=== VS ===>  app.db (actual tables on disk)
```

> [!WARNING]
> Alembic does **not** scan `.py` files on disk. A new model file (e.g., `app/posts.py`) is completely ignored (`No changes in schema detected`) until imported in `app/__init__.py`.

### Golden 3-Step Workflow & Git Mental Model
```text
1. Edit app/models.py
2. flask db migrate -m "describe change"   ← writes blueprint script (migrations/versions/)
3. flask db upgrade                        ← executes SQL on app.db
```
- Every migration file defines `upgrade()` (forward DDL) and `downgrade()` (reverse DDL).

| Command | Touches `app.db`? | Git Analogy |
| :--- | :--- | :--- |
| `flask db migrate -m "..."` | ❌ No (writes Python script only) | ≈ `git commit` snapshot |
| `flask db upgrade` | ✅ Yes (runs `upgrade()` + updates pointer) | ≈ apply / push changes |
| `flask db downgrade` | ✅ Yes (runs `downgrade()` + rewinds pointer) | ≈ `git revert` (keeps script file on disk!) |

- Adding pure Python methods (e.g. `set_password`) needs **no** migration.

### Hidden `alembic_version` Table & CLI Reference
```sql
CREATE TABLE alembic_version (
    version_num VARCHAR(32) NOT NULL,
    CONSTRAINT alembic_version_pkc PRIMARY KEY (version_num)
);
```
- `flask db current` literally queries `SELECT version_num FROM alembic_version;` and compares it against `migrations/versions/*.py`.

| Command | What It Shows / Does |
| :--- | :--- |
| `flask db init` | Create `migrations/` directory once |
| `flask db current` | Revision currently active in `app.db` |
| `flask db heads` | Newest migration script on disk |
| `flask db history` | All scripts on disk (still lists downgraded revisions!) |
| `flask db history -i` | Marks `(current)` active DB version and `(head)` newest script |
| `flask db history --verbose` | Full Rev ID, Parent Rev, path, timestamp, `-m` message |

### Common Messages, SQLite Batch Mode & Inspection
- **`no such table: user`:** model exists in Python, table not created in `app.db` → run `migrate` + `upgrade` (or `db.create_all()` for quick throwaway notebooks).
- **`Target database is not up to date`:** a migration script was already generated, but `upgrade` hasn't run yet → run `flask db upgrade` (do **not** re-run `migrate`).
- **`No changes in schema detected`:** `db.metadata` matches `app.db` (or the model file wasn't imported).
- **Silent `flask db upgrade`:** already at `(head)`.
- **SQLite `op.batch_alter_table('user')`:** works around SQLite's limited `ALTER TABLE` support by creating a shadow table, copying rows, and swapping on column edits/drops (common in `downgrade()`).
- **Dev-only full DB reset:** `flask db downgrade base` → `flask db upgrade` drops all tables (**deletes all rows**) and recreates them empty. **Never run in production.**
- **Inspecting `app.db`:** VS Code **SQLite Viewer** extension, **DB Browser for SQLite**, or zero-extension one-liner:
  ```powershell
  .\.py_venv\Scripts\python.exe -c "import sqlite3; con = sqlite3.connect('app.db'); print(con.execute('SELECT * FROM user;').fetchall()); print(con.execute('SELECT * FROM alembic_version;').fetchall())"
  ```

---

## 7. Auth, Sessions, Cookies & Security

### Password Hashing (`werkzeug.security`)
```text
scrypt:32768:8:1 $ vK92bM3a $ 8e3b2f...
   algorithm/cost    salt       digest
```
- **Algorithm + cost (`scrypt:32768:8:1`):** CPU/RAM cost factor slowing GPU/ASIC brute-force attacks.
- **Random per-user salt:** identical passwords produce different stored hashes (defeats Rainbow Tables).
- **One-way digest:** never decrypted; `check_password_hash` parses algorithm/cost/salt from the DB string, re-hashes the input, and performs a **constant-time comparison**.
- Wrap on `User` as `set_password(self, password)` and `check_password(self, password)`:
  - `user.set_password(plain)` mutates `self.password_hash` and returns `None` — call on an instance, never assign its return value.
  - `user.check_password(plain)` expects plaintext (`form.password.data`), never `user.password_hash` (re-hashing a hash always returns `False`).

### `UserMixin` Interface (`class User(UserMixin, db.Model):`)
| Property / Method | Logged-in `User` | Guest (`AnonymousUserMixin`) | Purpose |
| :--- | :--- | :--- | :--- |
| `is_authenticated` | `True` *(property, no `()` — returns `self.is_active`)* | `False` | Banned user (`is_active=False`) → `is_authenticated=False`, `is_anonymous=False` |
| `is_active` | `True` *(override to ban)* | `False` | Is the account allowed to sign in? |
| `is_anonymous` | `False` | `True` | Handy for templates (`{% if current_user.is_anonymous %}`) |
| `get_id()` | `str(self.id)` | `None` | Always `str` (works for UUIDs/emails/ObjectIds and text cookies) |

### End-to-End Login Flow & Stateless Client-Side Cookies
Web servers have **total amnesia between requests** — local `user` and `current_user` vanish once a response is sent.

1. **`GET /login`:** if `current_user.is_authenticated`, redirect to `index`; otherwise render `login.html`.
2. **`POST /login`:**
   - Query `user = db.session.scalar(sa.select(User).where(User.username == form.username.data))`.
   - Verify `user is not None and user.check_password(form.password.data)`.
   - Call `login_user(user, remember=form.remember_me.data)` → calls `user.get_id()`, writes `{"_user_id": "1"}` into `session`, and attaches:
     ```http
     Set-Cookie: session=eyJfdXNlcl9pZCI6IjEifQ...; HttpOnly; Path=/
     ```
   - **`login_user` writes zero DB rows.** The DB's job during login ends after checking the password.
3. **Every subsequent request:**
   - Browser sends `Cookie: session=eyJfdXNlcl9pZCI6IjEifQ...`.
   - Flask (the bouncer, *not* the browser) verifies the HMAC signature with server-only `SECRET_KEY` and calls `@login.user_loader`:
     ```python
     @login.user_loader
     def load_user(id):
         return db.session.get(User, int(id))
     ```
   - Returns `User` (becomes `current_user`, discarded after response) or `None` (treated as `AnonymousUserMixin`).

- **Signed ≠ encrypted:** Flask cookies are base64-readable — tamper-proof, **not** hidden. Never store passwords or secrets in `session`.
- **Flags:** `HttpOnly` blocks JS `document.cookie` (mitigates XSS theft); `Path=/` sends the cookie on every site route. Inspect in DevTools (`F12`) → **Network** / **Application → Cookies**.
- **Scaling (`SECRET_KEY` never leaves server):** Flask stores **0** sessions in RAM/DB — each browser carries its own signed cookie.
- **Why repeat `load_user(id)` instead of caching `current_user`:**
  - *In server RAM:* gigabytes at 1M users, unshared across worker processes, goes stale on edits/bans.
  - *Inside the cookie:* ~4 KB size limit, uploaded on every static request, stale on profile updates, user-readable.
  - *Sweet spot:* only the ID string in the cookie + sub-millisecond indexed PK lookup (cached per-request in Identity Map).
- **Cookie lifetimes:** `session` (`remember=False`) ends when browser closes; `remember_token` (`remember=True`) persists **365 days** by default; `logout_user()` sends expired cookies to delete both immediately.
- **Non-login cookies:** Flask `flash()` messages (stored in `session`!), user preferences, analytics, third-party ad tracking.

### Protected Routes, Open-Redirect Defense, Registration & Ownership
- Set `login.login_view = 'login'` in `app/__init__.py` so `@login_required` knows which endpoint to redirect to.
- **Decorator order:** keep `@app.route(...)` **above** `@login_required` so Flask registers the protected wrapper.
- Blocked access redirects to `/login?next=%2Findex`. Validate `next` with `urlsplit`:
  ```python
  next_page = request.args.get('next')
  if not next_page or urlsplit(next_page).netloc != '':
      next_page = url_for('index')
  return redirect(next_page)
  ```
  - Missing `next` → `url_for('index')`.
  - Relative path (`/index`) → `netloc == ''` → allowed.
  - External URL (`https://evil.com`) → `netloc != ''` → rejected (blocks open-redirect phishing).
- **Registration (`/register`):** redirect if already authenticated → stock (`Email`, `EqualTo('password')`) + custom uniqueness validators (`validate_username`/`validate_email`) → `user.set_password(...)` → `db.session.add(user)` + `commit()` → `flash` → redirect to `login`.
- **Logout (`/logout`):** `logout_user()` → redirect to `index` (bounces straight to `login` if `@login_required`).
- **Ownership check (`{% if user == current_user %}`):** `current_user` is a Werkzeug `LocalProxy`; `==` delegates to `UserMixin.__eq__` (`get_id()` equality), and both point to the same Identity Map object when viewing your own profile.

### Gravatar Avatars (`hashlib.md5`)
```python
def avatar(self, size):
    digest = md5(self.email.lower().encode('utf-8')).hexdigest()
    return f'https://www.gravatar.com/avatar/{digest}?d=identicon&s={size}'
```
- `.lower()` normalizes email casing.
- `.encode('utf-8')` is required — `md5` hashes raw **bytes**, not `str` (`TypeError: Strings must be encoded before hashing`).
- `.hexdigest()` returns URL-safe 32-char lowercase hex (vs. raw 16-byte `.digest()`).
- `d=identicon` (**not** `id=`) sets deterministic geometric fallback; `s={size}` sets square pixel dimension. Zero local storage — browser fetches from `gravatar.com`.

---

## 8. Error Handling & Logging

### Custom Error Handlers (`app/errors.py`, `404.html`, `500.html`)
```python
from flask import render_template
from app import app, db

@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    db.session.rollback()
    return render_template('500.html'), 500
```
- **Always return the HTTP status code tuple** (`return render_template(...), 404`) — omitting the second value makes Flask return **`200 OK`** even on an error page.
- **Why `db.session.rollback()` sits inside the `500` handler:** a failed DB op (e.g., `IntegrityError`) leaves `db.session` aborted; rolling back resets it so subsequent DB calls (even while rendering the error page) succeed.
- **Registration side effect:** import `errors` at the bottom of `app/__init__.py` (`from app import routes, models, errors`), otherwise the decorators never execute and Flask falls back to its plain default error pages.
- **Templates:** `404.html` and `500.html` extend `base.html` and link home with `{{ url_for('index') }}`.
- **Debug-mode behavior:** custom `500` handlers only render when `app.debug` is `False` (with `FLASK_DEBUG=1`, Werkzeug shows the interactive traceback debugger instead).

### Production Logging Gate (`if not app.debug:`)
In `app/__init__.py`, wrap email and file logging inside `if not app.debug:` (active when `FLASK_DEBUG=0` or running via a production WSGI server) so local typos don't spam emails or clutter log files.

### Email Alerts (`SMTPHandler`)
```python
if app.config['MAIL_SERVER']:
    auth = None
    if app.config['MAIL_USERNAME'] or app.config['MAIL_PASSWORD']:
        auth = (app.config['MAIL_USERNAME'], app.config['MAIL_PASSWORD'])
    secure = None
    if app.config['MAIL_USE_TLS']:
        secure = ()
    mail_handler = SMTPHandler(
        mailhost=(app.config['MAIL_SERVER'], app.config['MAIL_PORT']),
        fromaddr='noreply@' + app.config['MAIL_SERVER'],
        toaddrs=app.config['ADMINS'], subject='Application Failure',
        credentials=auth, secure=secure)
    mail_handler.setLevel(logging.ERROR)
    app.logger.addHandler(mail_handler)
```
- `mailhost` takes a `(host, port)` tuple; `toaddrs` takes a list of recipients (`ADMINS`).
- **`secure=()` vs. `None`:** passing an empty tuple `()` tells `SMTPHandler` to negotiate **TLS** (with no extra key/cert files); `None` disables TLS.
- `mail_handler.setLevel(logging.ERROR)` ensures emails only fire on `ERROR` / `CRITICAL` (not `INFO` or `WARNING`).
- **Config safety:** keep real email addresses and passwords in environment variables rather than hardcoding them in `config.py`.

### Rotating File Logs (`RotatingFileHandler`)
```python
if not os.path.exists('logs'):
    os.mkdir('logs')
file_handler = RotatingFileHandler(
    'logs/app.log', maxBytes=10240, backupCount=10
)
file_handler.setFormatter(logging.Formatter(
    '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
))
file_handler.setLevel(logging.INFO)
app.logger.addHandler(file_handler)

app.logger.setLevel(logging.INFO)
app.logger.info('Application Startup')
```
- **Rotation:** `maxBytes=10240` (10 KB) + `backupCount=10` automatically rotates old files (`app.log.1` … `app.log.10`) so logs never fill the disk.
- **Formatter placeholders:** `%(asctime)s` (timestamp), `%(levelname)s` (`INFO`/`ERROR`/etc.), `%(message)s` (log text), `%(pathname)s:%(lineno)d` (source file and line).
- **Two-gate level rule:** logs must pass *both* `app.logger.setLevel(...)` and the handler's level. Flask defaults to `WARNING`, so omitting `app.logger.setLevel(logging.INFO)` drops `info()` calls silently.
- **Keep `logs/` in `.gitignore`** so generated log files are never committed.

### Common Logging Gotchas (Caught in This Project)
| Bug | Impact | Fix |
| :--- | :--- | :--- |
| `app.config['MAIL_PASSWROD']` | `KeyError` on startup in non-debug mode whenever mail auth is set | `app.config['MAIL_PASSWORD']` |
| `os.mkdir('logs')` + `'log/hi.py'` | `FileNotFoundError` (`log/` doesn't exist) + `.py` extension for a plain text log | Use matching folder and `.log` extension (`'logs/app.log'`) |
| `RotatingFileHandler` indented inside `if app.config['MAIL_SERVER']:` | File logging silently stays off when no mail server is configured | Dedent one level so it sits directly under `if not app.debug:` |
| `formaddr=` in `SMTPHandler(...)` | Pylance flags both missing `fromaddr` and unknown `formaddr` | Rename kwarg to `fromaddr=` |

---

## 9. Tooling, Environment & Debugging

### `pip freeze > requirements.txt` & Transitive Dependencies
- Freezes **every** package installed in the active venv, including dependencies of dependencies:
  - **Flask:** `blinker`, `click`, `itsdangerous`, `Jinja2`, `MarkupSafe`, `Werkzeug`, `colorama`
  - **SQLAlchemy / Migrate:** `alembic`, `Mako`, `SQLAlchemy`, `typing_extensions`
  - **Flask-WTF:** `WTForms`
- Running `.ipynb` notebooks installs `ipykernel` / `ipython` / `jupyter_client` / `debugpy` etc. into `.py_venv`, so `pip freeze` captures those too — split dev/notebook deps into `requirements-dev.txt` before deploying.

### VS Code Pylance vs. Python Runtime
- **Static analysis warnings (`reportMissingImports`):** happen when Pylance picks global Python instead of `.py_venv` — code still runs fine inside the activated venv.
- **Multi-folder root trap:** when VS Code opens parent folder `C:\Developer` while the venv lives at `C:\Developer\Sandbox\.py_venv` (note the leading dot!), set the full path in `C:\Developer\.vscode\settings.json` and run `Developer: Reload Window`:
  ```json
  { "python.defaultInterpreterPath": "C:\\Developer\\Sandbox\\.py_venv\\Scripts\\python.exe" }
  ```
  *(When opened directly at `C:\Developer\Sandbox`, use `"${workspaceFolder}\\.py_venv\\Scripts\\python.exe"`.)*
- **`reportUndefinedVariable` vs. runtime:** Pylance flags missing imports (`flash`, `redirect`) immediately, whereas Python resolves function-body globals lazily — `GET` renders fine and `NameError` only fires when `POST` hits that branch.

### Reading Python Tracebacks (3-Step Scan)
1. **Start at the bottom:** read the exception class + message (`TemplateSyntaxError`, `BuildError`, `OperationalError`).
2. **Scan upward past `.py_venv\` / `site-packages\`:** stop at the **lowest frame pointing to your own project files**.
3. **Read the `^^^^` carets:** Python 3.11+ underlines the exact offending expression.
- Ignore subsequent `GET ...?__debugger__=yes&cmd=resource...` terminal lines — that's Werkzeug loading its interactive debugger UI.

### Jupyter Notebooks (`.ipynb`) Scratchpad Notes
- Production servers only run `.py` files; notebooks keep variables alive in a background **kernel** process (restarting wipes memory; numbers `[1]`, `[2]`, `[3]` show actual run order, not visual position).
- When a kernel starts outside the project folder (e.g. unsaved notebook), `from app import app` fails with `ModuleNotFoundError` — bootstrap Cell 1:
  ```python
  import sys
  sys.path.append(r'c:\Developer\Sandbox')
  from app import app, db
  from app.models import User
  import sqlalchemy as sa
  ctx = app.app_context()
  ctx.push()
  ```

### Pyright / Pylance False Positives & Venv Checks
- **`reportCallIssue` on `db.Model(...)`:** `Flask-SQLAlchemy` builds `__init__` dynamically at runtime, so Pylance flags `No parameter named "..."` on valid model kwargs (`User(name=..., email=...)`).
- **`reportAttributeAccessIssue` on `login.login_view = 'login'`:** Pylance flags Flask-Login's dynamically typed attribute assignment even though it is valid at runtime; silence inline with `# pyright: ignore[reportAttributeAccessIssue]`.
- **Real kwarg typos look similar (`reportCallIssue`):** if Pylance reports *both* a missing required parameter and an unknown parameter name, check spelling before silencing `reportCallIssue`.
- **`# pyright: ignore[...]` must be inline:** place it at the **end of the same line** as the call — putting it on a standalone line below does nothing.
- **Watch which venv runs:** when multiple projects live under `C:\Developer\`, check traceback paths so you don't accidentally run `Active` with `Sandbox\.py_venv`.

---

## 10. Design Thinking & Black-Box Method

### The 5-Step Black-Box Process
Before reading or writing code for any feature, write a 4-line card in plain English:
1. **Name the box:** one sentence describing its single job (no tech jargon; if you need *"and"* twice, split it).
2. **List inputs (and *non*-inputs):** separate untrusted browser/URL inputs from server-owned facts (e.g., `role` is NOT an input to `/register/student` — the box sets it).
3. **List guarantees (contract):** preconditions before running and postconditions after (unique email, hashed password, both `User` + profile saved together).
4. **List *every* exit (output):** cover `GET`, valid `POST`, invalid `POST`, already-logged-in, missing record, duplicate record, and unauthorized.
5. **Open the lid & audit code against the card:** check right values/types (`.data`, `int`), every guarantee upheld, and every branch returning an output.

### Companion Mental Models
| Model | Core Question | Example in Flask Apps |
| :--- | :--- | :--- |
| **Trust Boundary / Adversarial** | *"What if the user lies or edits HTML?"* | Never take `role` from a free-text form field |
| **Make Illegal States Unrepresentable** | *"Can bad data be blocked by structure?"* | Separate profile tables, `unique=True`, role-specific routes |
| **Single Source of Truth (DRY)** | *"Can two copies drift apart?"* | `User`, `BaseRegistrationForm`, matching `form.<field>` in templates |
| **Data-First (Schema-Driven)** | *"What does the data shape dictate?"* | `int` DB columns → `IntegerField` in WTForms |
| **Separation of Concerns** | *"If I replaced HTML with a CLI, what stays?"* | `models.py` (data), `forms.py` (input), `routes.py` (flow), `templates/` (display) |
| **Failure-First (Inversion)** | *"How does this break?"* | Empty form, duplicate email, `/logout` while logged out, external `?next=` |
| **White-Box Thinking** | *"How does it work under the hood?"* | Pop the hood to learn/debug; use black-box to design boundaries |
