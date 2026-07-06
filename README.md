# wartexny bypass

Небольшая Windows-утилита для Telegram Desktop и форков вроде AyuGram. Поднимает локальный SOCKS5-прокси, пробует вести Telegram-трафик через WebSocket и, если что-то не взлетело, откатывается на обычный TCP.

Я делал это как vibe-coded проект под себя: чтобы Telegram на ПК меньше тупил с загрузкой сообщений, медиа и файлов на проблемных маршрутах. Это не магическая кнопка “починить интернет”, результат зависит от провайдера и конкретного DC, но попробовать можно за минуту.

## Скачать

Готовый Windows exe лежит в релизах:

[Скачать wartexny-bypass.exe](https://github.com/The-wartexny/tg-bypass/releases/latest)

## Как выглядит

| Панель | Статус и пинг | Настройки |
|---|---|---|
| ![Панель wartexny bypass](docs/images/tray-panel.png) | ![Статус и пинг DC](docs/images/status.png) | ![Настройки wartexny bypass](docs/images/settings.png) |

## Что умеет

- Автоматически добавляет прокси в Telegram через `tg://socks`.
- Если стоит несколько клиентов, например Telegram Desktop и AyuGram Desktop, спрашивает куда открыть ссылку.
- Показывает статистику соединений, трафика, WS/TCP fallback и ошибок.
- Проверяет latency до Telegram DC через WebSocket handshake.
- Дает два простых профиля: **Низкий пинг** и **Стабильность**.
- Позволяет менять порт, host, DC -> IP маппинги, таймауты, TCP_NODELAY и keepalive.
- Работает из трея, без консоли и лишнего шума.

## Быстрый старт

1. Скачайте `wartexny-bypass.exe` из [latest release](https://github.com/The-wartexny/tg-bypass/releases/latest).
2. Запустите файл.
3. Нажмите по иконке в трее.
4. В панели нажмите **Открыть в Telegram**.
5. Если Telegram спросит подтверждение, примените SOCKS5-прокси.

По умолчанию прокси слушает:

```text
127.0.0.1:1080
```

## Как это работает

```text
Telegram Desktop -> SOCKS5 127.0.0.1:1080 -> wartexny bypass -> WSS/TCP -> Telegram DC
```

Коротко:

1. Приложение поднимает локальный SOCKS5-прокси.
2. Telegram подключается к нему как к обычному SOCKS5.
3. Прокси определяет Telegram DC.
4. Для Telegram-трафика пробуется WebSocket-маршрут.
5. Если WebSocket не подходит, соединение уходит через TCP fallback.

## Ручная настройка Telegram

Если автоматическая ссылка не сработала:

1. Telegram -> **Настройки** -> **Продвинутые настройки** -> **Тип подключения** -> **Прокси**.
2. Добавьте прокси:
   - **Тип:** SOCKS5
   - **Сервер:** `127.0.0.1`
   - **Порт:** `1080`
   - **Логин/Пароль:** пусто

## Запуск из исходников

```bash
pip install -r requirements.txt
python windows.py
```

Консольный режим:

```bash
python proxy/tg_ws_proxy.py [--port PORT] [--dc-ip DC:IP ...] [-v]
```

| Аргумент | По умолчанию | Описание |
|---|---|---|
| `--port` | `1080` | Порт локального SOCKS5-прокси |
| `--host` | `127.0.0.1` | IP, на котором слушает прокси |
| `--dc-ip` | `2:149.154.167.220`, `4:149.154.167.220` | Целевой IP для DC |
| `-v`, `--verbose` | выкл. | Подробное логирование |

## Конфиг

Tray-версия хранит настройки тут:

```text
%APPDATA%/wartexny bypass/config.json
```

Пример:

```json
{
  "host": "127.0.0.1",
  "port": 1080,
  "dc_ip": [
    "2:149.154.167.220",
    "4:149.154.167.220"
  ],
  "verbose": false,
  "optimization_mode": "low_ping",
  "tcp_nodelay": true,
  "keepalive": true,
  "connect_timeout": 6.0
}
```

## Сборка exe через Nuitka

```bash
python -m nuitka windows.py --standalone --onefile --enable-plugin=tk-inter --include-package=proxy --include-package-data=customtkinter --include-package=pystray --include-package=PIL --include-package=cryptography --windows-console-mode=disable --windows-icon-from-ico=icon.ico --output-dir=dist_nuitka --output-filename=wartexny-bypass.exe
```

## Важно

Проект не обещает одинаковый результат на любой сети. Где-то будет лучше, где-то разницы почти не будет. Проверяйте через окно **Статус и пинг DC** и подбирайте настройки под свой маршрут.

## Лицензия

[MIT License](LICENSE)
