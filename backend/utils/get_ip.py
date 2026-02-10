from fastapi import Request


def get_client_ip(request: Request) -> str:
    """
    Получает реальный IP адрес клиента с учетом прокси

    Проверяет заголовки в следующем порядке:
    1. X-Forwarded-For (первый IP в списке)
    2. X-Real-IP
    3. request.client.host (прямое подключение)
    """
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()

    real_ip = request.headers.get("X-Real-IP")
    if real_ip:
        return real_ip.strip()

    if request.client and request.client.host:
        return request.client.host

    return "unknown"
