"""AI-помощник: без ключа — поиск по инструкции (с ошибками в словах), темы и кнопки по правам,
с ключом — ответ AI (Groq подменён), сломался Groq — снова поиск, лимиты."""
import httpx

from conftest import new_client
from test_sales import make_user


def ask(client, q, **extra):
    r = client.post("/api/helpbot/ask", json={"question": q, **extra})
    assert r.status_code == 200, r.text
    return r.json()


def test_search_without_ai(owner):
    assert owner.get("/api/helpbot/status").json() == {"ai": False}
    a = ask(owner, "гост ушол без плова как удалить чек")
    assert a["source"] == "search" and "Удалить продажу" in a["answer"] and a["links"] == ["/sale"]
    assert "AI ещё не подключён" in ask(owner, "какая завтра погода")["answer"]
    assert "AI ҳоло пайваст нест" in ask(owner, "абвгд", lang="tj")["answer"]


def test_topics_and_links_by_rights(owner):
    cashier = make_user(owner, "kassa", ["sales"])
    a = ask(cashier, "как добавить сотрудника и дать права")  # тема «Сотрудники» кассиру не видна
    assert "Сотрудники и доступ" not in a["answer"] and "/users" not in a["links"]
    cook = make_user(owner, "cook", ["kitchen"])
    a = ask(cook, "повар как отметить готово")
    assert "Экран кухни" in a["answer"] and a["links"] == ["/kitchen"]
    assert new_client().post("/api/helpbot/ask", json={"question": "x"}).status_code == 401


def test_ai_answer_and_fallback(owner, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "groq_api_key", "test-key")
    sent = {}

    def fake_post(url, **kw):
        sent.update(kw["json"])
        return httpx.Response(200, request=httpx.Request("POST", url), json={"choices": [{"message": {
            "content": "Откройте «Продажа» и нажмите на чек.\nССЫЛКИ: /sale, /users, /admin"}}]})

    monkeypatch.setattr(httpx, "post", fake_post)
    cashier = make_user(owner, "kassa", ["sales"])
    assert cashier.get("/api/helpbot/status").json() == {"ai": True}
    a = ask(cashier, "чек ошибся", history=[{"role": "user", "text": "привет"}, {"role": "assistant", "text": "Салом!"}])
    assert a == {"answer": "Откройте «Продажа» и нажмите на чек.", "links": ["/sale"], "source": "ai"}  # /users и /admin — нельзя
    system = sent["messages"][0]["content"]
    assert "## Удалить чек" not in system and "Удалить чек" in system.split("Инструкция:")[0]  # недоступное — только названием
    assert "## Как продать" in system and "## Сотрудники" not in system  # подробно — только подходящие и разрешённые темы
    assert [m["role"] for m in sent["messages"]] == ["system", "user", "assistant", "user"]

    def broken(url, **kw):
        raise httpx.ConnectError("нет связи")

    monkeypatch.setattr(httpx, "post", broken)
    a = ask(cashier, "как продать плов")
    assert a["source"] == "search" and "AI сейчас занят" in a["answer"] and "Продать" in a["answer"]
    assert "AI ҳоло банд" in ask(cashier, "абвгд", lang="tj")["answer"]


def test_limits(owner, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "helpbot_user_hourly", 2)
    ask(owner, "склад")
    ask(owner, "склад")
    r = owner.post("/api/helpbot/ask", json={"question": "склад"})
    assert r.status_code == 429 and r.json()["code"] == "helpbot_limit"
    assert owner.post("/api/helpbot/ask", json={"question": "x" * 1001}).status_code == 422
