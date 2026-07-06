# wartexny bypass

Черная брендированная сборка локального SOCKS5-прокси для Telegram Desktop.
Прокси перенаправляет Telegram-трафик через WebSocket-соединения к выбранным DC и автоматически откатывается на прямой TCP, если WS недоступен.

Ожидаемый эффект похож на hosts-настройки для Web Telegram: быстрее могут открываться сообщения, медиа, загрузки и скачивания файлов. Реальный результат зависит от провайдера, маршрута и выбранного DC.

## Скачать

Готовая Windows-сборка лежит в релизах:

[Скачать wartexny-bypass.exe](https://github.com/The-wartexny/tg-bypass/releases/latest)

## Фичи

- Черная GUI-тема и брендинг **wartexny bypass**
- Черная панель управления из трея вместо белого Windows-меню
- Выбор Telegram-клиента при открытии прокси, если установлены Telegram Desktop, AyuGram или другие форки
- Профили оптимизации: **Низкий пинг** и **Стабильность**
- TCP_NODELAY для уменьшения задержки маленьких пакетов
- TCP keepalive для более живучих долгих соединений
- Настраиваемый таймаут подключения
- Окно статуса с трафиком, WS/TCP fallback, ошибками, blacklist и cooldown DC
- Проверка latency до DC через WebSocket handshake прямо из GUI

## Как это работает

```text
Telegram Desktop -> SOCKS5 (127.0.0.1:1080) -> wartexny bypass -> WSS (kws*.web.telegram.org) -> Telegram DC
```

1. Приложение поднимает локальный SOCKS5-прокси на `127.0.0.1:1080`.
2. Перехватывает подключения к IP-адресам Telegram.
3. Извлекает DC ID из MTProto obfuscation init-пакета.
4. Устанавливает WebSocket TLS-соединение к соответствующему DC.
5. Если WS недоступен, автоматически переключается на прямое TCP-соединение.

## Быстрый старт

### Windows

Скачайте `wartexny-bypass.exe` из [latest release](https://github.com/The-wartexny/tg-bypass/releases/latest) и запустите.

При первом запуске откроется окно подключения Telegram Desktop. После этого приложение работает из системного трея.

**Трей:**

Левый клик по иконке открывает черную панель. Нативное белое Windows-меню скрыто.

В черной панели доступны: открытие Telegram, выбор клиента, статус и пинг DC, перезапуск, настройки, логи и выход.

### Запуск из исходников

```bash
pip install -r requirements.txt
python windows.py
```

### Консольный режим

```bash
python proxy/tg_ws_proxy.py [--port PORT] [--dc-ip DC:IP ...] [-v]
```

| Аргумент | По умолчанию | Описание |
|---|---|---|
| `--port` | `1080` | Порт SOCKS5-прокси |
| `--host` | `127.0.0.1` | IP, на котором слушает локальный прокси |
| `--dc-ip` | `2:149.154.167.220`, `4:149.154.167.220` | Целевой IP для DC |
| `-v`, `--verbose` | выкл. | Подробное логирование |

## Настройка Telegram Desktop

### Автоматически

Левый клик по иконке в трее -> **Открыть в Telegram**.

Если найдено несколько клиентов, например Telegram Desktop и AyuGram Desktop, приложение спросит, куда добавить прокси.

### Вручную

1. Telegram -> **Настройки** -> **Продвинутые настройки** -> **Тип подключения** -> **Прокси**.
2. Добавить прокси:
   - **Тип:** SOCKS5
   - **Сервер:** `127.0.0.1`
   - **Порт:** `1080`
   - **Логин/Пароль:** оставить пустыми

## Конфигурация

Tray-приложение хранит данные в `%APPDATA%/wartexny bypass`:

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

## Лицензия

[MIT License](LICENSE)
