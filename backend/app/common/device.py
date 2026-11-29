"""Короткое понятное название устройства по заголовку User-Agent (для журнала входов)."""


def describe_device(user_agent: str | None) -> str:
    ua = (user_agent or "").lower()
    if not ua:
        return "—"
    if "iphone" in ua:
        system = "iPhone"
    elif "ipad" in ua:
        system = "iPad"
    elif "android" in ua:
        system = "Android"
    elif "windows" in ua:
        system = "Windows"
    elif "mac os" in ua or "macintosh" in ua:
        system = "Mac"
    elif "linux" in ua:
        system = "Linux"
    else:
        system = "?"
    if "edg/" in ua:
        browser = "Edge"
    elif "yabrowser" in ua:
        browser = "Яндекс"
    elif "opr/" in ua or "opera" in ua:
        browser = "Opera"
    elif "firefox" in ua:
        browser = "Firefox"
    elif "chrome" in ua or "crios" in ua:
        browser = "Chrome"
    elif "safari" in ua:
        browser = "Safari"
    else:
        browser = ""
    return f"{system} · {browser}" if browser else system
