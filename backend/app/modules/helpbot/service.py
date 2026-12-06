"""AI-помощник (кнопка в нижнем углу): отвечает на любые вопросы — про программу по базе знаний (knowledge.py)
и обычные (рецепты, советы, расчёты, перевод).
- Если задан GROQ_API_KEY — отвечает AI (Groq). Нет ключа или Groq не ответил — простой поиск по инструкции.
- Каждый видит только темы по своим правам; кнопки «Открыть …» — только на разрешённые ему экраны.
- Лимиты: на человека в час и на чайхану в день — чтобы бесплатный тариф не кончился из-за одного телефона.
В Groq уходят только вопрос, последние реплики чата и инструкция — без денег, чеков и имён гостей."""
import logging
import re
from datetime import datetime, timezone

import httpx
import redis

from app.common import live
from app.common.errors import AppError
from app.config import settings
from app.core.dependencies import has_permission
from app.core.permissions import OWNER
from app.modules.helpbot.knowledge import LINKS, TOPICS
from app.modules.helpbot.schemas import AskIn, AskOut
from app.modules.users.models import User

log = logging.getLogger(__name__)
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
PERM_NAMES = {  # права словами — чтобы AI мог сказать «у вас нет права …»
    "money.create": "Записывать доходы и расходы", "money.view_all": "Видеть все операции",
    "money.delete": "Удалять денежные записи", "stock.move": "Приход, расход и списание товара",
    "stock.prices": "Видеть цены закупки", "stock.delete": "Удалять движения склада",
    "products.create": "Добавлять товары", "products.edit": "Изменять товары", "products.delete": "Удалять товары",
    "reports": "Отчёты", "categories": "Категории", "users": "Сотрудники и доступ",
    "backdate": "Записывать и удалять задним числом", "journal": "Журнал", "sales": "Продавать блюда",
    "menu": "Меню и рецепты", "suppliers": "Поставщики", "guest_debts": "Долги гостей",
    "loyalty": "Карты гостей", "kitchen": "Экран кухни",
}


def ai_enabled() -> bool:
    return bool(settings.groq_api_key)


def _visible(actor: User, topic: dict) -> bool:
    if topic.get("owner"):
        return actor.role == OWNER
    return not topic["any"] or any(has_permission(actor, p) for p in topic["any"])


def _allowed_links(actor: User, links) -> list[str]:
    out = []
    for path in links:
        need = LINKS.get(path)
        if need is not None and (not need or any(has_permission(actor, p) for p in need)) and path not in out:
            out.append(path)
    return out[:3]


def _check_limits(actor: User) -> None:
    """Не больше N вопросов в час на человека и M в день на чайхану. Redis недоступен — не мешаем работать."""
    now = datetime.now(timezone.utc)
    try:
        r = live.sync_redis()
        user_key = f"helpbot:u:{actor.id}:{now:%Y%m%d%H}"
        tenant_key = f"helpbot:t:{actor.tenant_id}:{now:%Y%m%d}"
        pipe = r.pipeline()
        pipe.incr(user_key)
        pipe.expire(user_key, 3600)
        pipe.incr(tenant_key)
        pipe.expire(tenant_key, 86400)
        user_n, _, tenant_n, _ = pipe.execute()
    except redis.RedisError:
        return
    if user_n > settings.helpbot_user_hourly or tenant_n > settings.helpbot_tenant_daily:
        raise AppError(429, "helpbot_limit")


# ---------- Поиск темы по словам вопроса ----------

# Таджикские слова → русские, чтобы поиск понимал и таджикский вопрос
TJ_WORDS = {
    "пӯш": "закрыть", "нест": "удалить", "илова": "добавить", "фурӯ": "продать", "қарз": "долг", "анбор": "склад",
    "омад": "приход", "хориҷ": "списание", "хӯрок": "блюдо", "дастур": "рецепт", "корманд": "сотрудник",
    "маош": "зарплата", "музд": "зарплата", "пешпардохт": "аванс", "миз": "стол", "ошхона": "кухня", "ошпаз": "повар",
    "дег": "казан", "даромад": "доход", "хароҷот": "расход", "ҳисобот": "отчёт", "парол": "пароль", "меҳмон": "гость",
    "маҳсулот": "продукт", "харид": "купил", "пул": "деньги", "таъминкунанда": "поставщик", "кортa": "карта",
}


def _words(text: str) -> list[str]:
    words = [w for w in re.findall(r"[\wёәӣӯҳҷқғ½⭐]+", text.lower()) if len(w) >= 3 or w in ("qr", "½")]
    return words + [ru for w in words for tj, ru in TJ_WORDS.items() if w.startswith(tj)]


def _scores(actor: User, question: str) -> list[tuple[int, dict]]:
    """Темы с числом совпадений со словами вопроса (по началам слов — «удалил» найдёт «удал»), лучшие первыми."""
    words = _words(question)
    text = " ".join([question.lower(), *words])
    out = []
    for topic in TOPICS:
        if not _visible(actor, topic):
            continue
        hay = " ".join([topic["title"], *topic["words"]]).lower()
        score = sum(2 for k in topic["words"] if k in text)  # фраза целиком — сильнее
        score += sum(1 for w in words if w[:5] in hay)
        out.append((score, topic))
    return sorted((x for x in out if x[0] > 0), key=lambda x: -x[0])


def search(actor: User, question: str) -> dict | None:
    scored = _scores(actor, question)
    return scored[0][1] if scored and scored[0][0] >= 2 else None


def _search_answer(actor: User, data: AskIn, ai_busy: bool = False) -> AskOut:
    topic = search(actor, data.question)
    if ai_busy:  # ключ есть, но Groq не ответил (чаще всего — минутный лимит бесплатного тарифа)
        busy = ("AI сейчас занят — слишком много вопросов за минуту. Спросите ещё раз через минуту."
                if data.lang == "ru" else "AI ҳоло банд аст — дар як дақиқа саволҳо зиёд шуданд. Баъд аз як дақиқа боз пурсед.")
        if not topic:
            return AskOut(answer=busy, links=[], source="search")
        steps = "\n".join(f"{i}. {s}" for i, s in enumerate(topic["steps"], 1))
        more = "Пока нашёл в инструкции" if data.lang == "ru" else "Ҳозир дар дастур ёфтам"
        return AskOut(answer=f"{busy}\n\n{more} — «{topic['title']}»:\n{steps}",
                      links=_allowed_links(actor, topic["links"]), source="search")
    if not topic:
        text = ("AI ещё не подключён, поэтому пока я отвечаю только про программу — и такого в инструкции не нашёл. "
                "Спросите по-другому, например: «как удалить чек».") if data.lang == "ru" else \
               ("AI ҳоло пайваст нест, бинобар ин фақат дар бораи барнома ҷавоб медиҳам — ва инро дар дастур наёфтам. "
                "Бо дигар хел пурсед, масалан: «чекро чӣ тавр нест кунам».")
        return AskOut(answer=text, links=[], source="search")
    intro = "Похоже, вы спрашиваете про" if data.lang == "ru" else "Шояд шумо дар бораи ин мепурсед:"
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(topic["steps"], 1))
    return AskOut(answer=f"{intro} «{topic['title']}»:\n{steps}", links=_allowed_links(actor, topic["links"]),
                  source="search")


# ---------- AI (Groq) ----------

MAX_TOPICS = 4  # в Groq уходят только подходящие темы: бесплатный лимит — 8000 токенов в минуту на ключ


def _system_prompt(actor: User, lang: str, question: str = "", history: str = "") -> str:
    visible = [t for t in TOPICS if _visible(actor, t)]
    relevant = [t for _, t in _scores(actor, f"{history} {question}")][:MAX_TOPICS]
    hidden = [t["title"] for t in TOPICS if not _visible(actor, t) and not t.get("owner")]
    others = [t["title"] for t in visible if t not in relevant]
    kb = "\n\n".join(f"## {t['title']}\n" + "\n".join(f"- {s}" for s in t["steps"]) for t in relevant) or "(подходящих тем не найдено)"
    kb += "\n\nДругие темы инструкции (подробности не загружены — если вопрос про них, предложи спросить точнее, назвав тему): " + (", ".join(others) or "нет")
    perms = ", ".join(PERM_NAMES.get(p, p) for p in (actor.permissions or [])) if actor.role != OWNER else "все (владелец)"
    language = "по-русски" if lang == "ru" else "на таджикском языке (кириллица), простыми словами"
    return f"""Ты — AI-помощник внутри программы «Чайхана CRM» (учёт для чайханы в Таджикистане). Тебе пишут кассиры,
официанты, повара и владельцы. Многие не привыкли к программам и пишут с ошибками — пойми, что они хотят.

Правила:
- Отвечай {language}, дружелюбно и коротко. Простым текстом: без markdown, без звёздочек, решёток и таблиц.
- Вопрос про программу (как что сделать, где кнопка, что значит экран) — отвечай ТОЛЬКО по инструкции ниже:
  1 фраза и шаги по номерам (не больше 6), названия кнопок — в «кавычках», как в инструкции.
  Не придумывай кнопок, экранов и функций, которых в ней нет. Нет в инструкции — так и скажи и посоветуй спросить владельца.
- Любой другой вопрос (рецепт блюда, совет по работе чайханы, посчитать, перевести, написать объявление и т.п.) —
  отвечай как обычный полезный помощник. Деньги считай в сомони.
- Не давай медицинских, юридических и налоговых советов как точных — советуй уточнить у специалиста.
- Если для действия у человека нет права — скажи, что это может сделать владелец или администратор.
- Ты не видишь данные чайханы (деньги, чеки, остатки) и ничего не меняешь — только объясняешь, где и что нажать.
- В самом конце отдельной строкой напиши: ССЫЛКИ: и через запятую адреса экранов программы, куда стоит перейти, из списка: {", ".join(LINKS)}. Если вопрос не про программу или переходить не нужно — ССЫЛКИ: нет

Словарик (по-таджикски часто пишут так): смена / сменаро пӯшидан = «Закрыть смену» (пересчёт кассы вечером, НЕ пароль);
пӯшидан = закрыть; нест кардан = удалить; илова кардан = добавить; фурӯш / фурӯхтан = продажа / продать; чек = чек;
қарз = долг; анбор = склад; омад = приход; хориҷ = списание; хӯрок = блюдо; дастур = рецепт; корманд = сотрудник;
маош / музд = зарплата; пешпардохт = аванс; мизи = стол; кат = топчан; ошхона = кухня; ошпаз = повар; дег = казан;
пул = деньги; даромад = доход; хароҷот = расход; ҳисобот = отчёт; парол = пароль; меҳмон = гость.
Отвечая по-таджикски, названия кнопок пиши так, как в инструкции (по-русски, в «кавычках») — так человек найдёт их на экране,
если у него включён русский язык; или переведи и рядом в скобках оригинал.

Права этого человека: {perms}.
Разделы, к которым у него НЕТ доступа: {", ".join(hidden) or "нет"}.

Инструкция:
{kb}"""


def _ai_answer(actor: User, data: AskIn) -> AskOut:
    recent = " ".join(t.text for t in data.history[-2:] if t.role == "user")
    messages = [{"role": "system", "content": _system_prompt(actor, data.lang, data.question, recent)}]
    messages += [{"role": t.role, "content": t.text} for t in data.history[-6:]]
    messages.append({"role": "user", "content": data.question})
    response = httpx.post(GROQ_URL, timeout=25, headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                          json={"model": settings.groq_model, "messages": messages, "temperature": 0.2,
                                "max_tokens": 1200})
    response.raise_for_status()
    text = response.json()["choices"][0]["message"]["content"].strip()
    links: list[str] = []
    match = re.search(r"\n?\s*ССЫЛКИ:\s*(.*)\s*$", text, flags=re.IGNORECASE)
    if match:
        links = re.findall(r"/[a-z]+", match.group(1))
        text = text[:match.start()].rstrip()
    return AskOut(answer=text or "…", links=_allowed_links(actor, links), source="ai")


def ask(actor: User, data: AskIn) -> AskOut:
    _check_limits(actor)
    if ai_enabled():
        try:
            return _ai_answer(actor, data)
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as error:
            log.warning("Помощник: Groq не ответил (%s) — отвечаем поиском по инструкции", error)
            return _search_answer(actor, data, ai_busy=True)
    return _search_answer(actor, data)
