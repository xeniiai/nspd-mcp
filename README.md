# nspd-mcp: MCP-сервер НСПД и открытых кадастровых данных

MCP-сервер для AI-агентов: поиск объектов недвижимости в [НСПД](https://nspd.gov.ru) (Национальная система пространственных данных, открытая кадастровая карта Росреестра). Работает в Cursor, Claude Desktop, Claude Code и других клиентах Model Context Protocol.

По кадастровому номеру, адресу или координатам можно получить земельный участок, здание, сооружение, кадастровый квартал: адрес, площадь, слой НСПД и связанные сведения. Официальную выписку ЕГРН сервер не заменяет.

Это форк [aptkzzz/nspd-mcp](https://github.com/aptkzzz/nspd-mcp) версии 1.0.3. В выдаче для агентов сохраняются кадастровый номер, адрес и площадь; поиск по координатам без `layer_names` ходит в слои по умолчанию.

**Экспериментальный прототип.** Данные НСПД могут быть неполными, устаревшими или временно недоступными. Не используйте ответы сервера для юридически значимых решений.

## English

MCP server for Russia's National Spatial Data System (NSPD, [nspd.gov.ru](https://nspd.gov.ru)), the public cadastral map used for Rosreestr open data. Use it from Cursor, Claude Desktop, Claude Code, and other Model Context Protocol clients.

Look up a land plot, building, structure, or cadastral quarter by cadastral number, address, or WGS84 coordinates. The server returns address, area, NSPD layer, and related public fields. It does not replace an official EGRN extract. Layer names and many property values stay in Russian.

PyPI package `nspd-mcp` currently points to the upstream 1.0.2 repository. Install this version from GitHub:

```bash
pip install git+https://github.com/xeniiai/nspd-mcp.git
nspd-mcp
```

Cursor / Claude Desktop (`mcp.json`):

```json
{
  "mcpServers": {
    "nspd": {
      "command": "nspd-mcp"
    }
  }
}
```

| Tool | Purpose |
|---|---|
| `search_objects` | Search by cadastral number or address text |
| `get_feature_by_cn` | Object card by cadastral number, e.g. `77:01:0001001:1018` |
| `get_feature_details` | Extra tabs: land parts, permitted use, related plots |
| `search_at_coordinates` | Objects at a point. Latitude first, then longitude: `55.7539`, `37.6208` |
| `search_in_polygon` | Objects inside a GeoJSON polygon |
| `get_server_metrics` | Server metrics and config |

`search_at_coordinates` returns an empty list if latitude and longitude are swapped, if the point misses the requested layer, or if the cadastral number is stale. If NSPD blocks the request, set `PYNSPD_PROXY`. The process queries NSPD from the machine where it runs.

Experimental prototype. Not affiliated with Rosreestr or NSPD. Data may be incomplete or temporarily unavailable.

## Быстрый старт

Пакет `nspd-mcp` на PyPI сейчас указывает на исходный репозиторий 1.0.2. Эту версию ставьте из GitHub:

```bash
pip install git+https://github.com/xeniiai/nspd-mcp.git
nspd-mcp
```

Из исходников:

```bash
git clone https://github.com/xeniiai/nspd-mcp.git
cd nspd-mcp
pip install -e .
nspd-mcp
```

### Cursor

В `~/.cursor/mcp.json` или `.cursor/mcp.json` проекта:

```json
{
  "mcpServers": {
    "nspd": {
      "command": "nspd-mcp"
    }
  }
}
```

Если команда `nspd-mcp` не находится в PATH, укажите полный путь к бинарнику из того же окружения, куда ставили пакет.

### Claude Desktop

В конфиг MCP добавьте тот же блок `mcpServers`, что и для Cursor, затем перезапустите клиент.

### Docker

```bash
docker build -t nspd-mcp .
docker run -i --rm nspd-mcp
docker run --rm -p 8000:8000 nspd-mcp --transport http
```

HTTP и SSE слушают порт `8000`. Streamable HTTP доступен по `/mcp`.

## Что умеет

- Найти объект по кадастровому номеру: `77:01:0001001:1018`
- Найти квартал: `77:01:0001001`
- Найти часть земельного участка: `77:01:0001001:1018/1`
- Искать по тексту адреса
- Искать объекты в точке по широте и долготе WGS84
- Искать объекты внутри полигона GeoJSON
- Открыть вкладки объекта: части ЗУ, ВРИ, связанные участки, состав ЕЗП

Примеры запросов к агенту:

- «Найди в НСПД участок 77:01:0001001:1018»
- «Что стоит в точке 55.7539, 37.6208?»
- «Какой вид разрешённого использования у этого участка?»

Координаты для Москвы: сначала широта `55.75`, потом долгота `37.62`. Если поменять их местами, поиск вернёт пустой список.

## Инструменты MCP

| Инструмент | Назначение |
|---|---|
| `search_objects` | Поиск по кадастровому номеру или тексту адреса |
| `get_feature_by_cn` | Карточка объекта по кадастровому номеру |
| `get_feature_details` | Вкладки: `land_parts`, `land_links`, `permission_type`, `composition_land`, `build_parts`, `objects` |
| `search_at_coordinates` | Объекты в точке. По умолчанию слои: участки ЕГРН, здания, кварталы, сооружения, ОНС |
| `search_in_polygon` | Объекты в полигоне GeoJSON, при необходимости с авто-разбиением |
| `get_server_metrics` | Метрики и конфигурация сервера |

## Ресурсы и промпты

| URI / промпт | Описание |
|---|---|
| `nspd://layers` | Список слоёв НСПД, около 60 штук |
| `nspd://feature/{cn}` | Данные объекта по кадастровому номеру |
| `nspd://health` | Проверка, что сервер достучался до НСПД |
| `analyze_land_plot` | Разбор одного земельного участка |
| `compare_properties` | Сравнение двух объектов |

Имена слоёв в НСПД русские: `"Земельные участки из ЕГРН"`, `"Здания"`, `"Кадастровые кварталы"`. Полный список отдаёт `nspd://layers`.

## Запуск

```bash
nspd-mcp                                 # stdio, для Cursor и Claude Desktop
nspd-mcp --transport sse --port 8000
nspd-mcp --transport http --port 8000
```

Параметры задаются переменными `PYNSPD_*`:

| Переменная | По умолчанию | Описание |
|---|---|---|
| `PYNSPD_CLIENT_TIMEOUT` | `30` | Таймаут запросов к НСПД, сек |
| `PYNSPD_CLIENT_RETRIES` | `5` | Повторы при ошибке |
| `PYNSPD_CACHE_PATH` | `./.nspd_cache` | Каталог HTTP-кэша |
| `PYNSPD_CACHE_TTL` | `86400` | Время жизни кэша, сек |
| `PYNSPD_PROXY` | — | HTTP/HTTPS прокси |
| `PYNSPD_TRANSPORT` | `stdio` | `stdio`, `sse` или `http` |
| `PYNSPD_LOG_LEVEL` | `INFO` | Уровень логов |
| `PYNSPD_LOG_FORMAT` | `json` | `json` или `console` |

## Если поиск ничего не нашёл

`search_at_coordinates` возвращает пустой список в трёх обычных случаях: широта и долгота перепутаны; в точке нет объекта нужного слоя (на открытой площади часто нет здания); кадастровый номер устарел и в НСПД его уже нет. Для проверки живого объекта можно взять `77:01:0001001:1018`.

Если НСПД отвечает отказом или блокирует IP, задайте `PYNSPD_PROXY`. Сервер ходит в НСПД с той машины, где он запущен.

## Ограничения

- Сервер не связан с Росреестром и НСПД. Это неофициальный клиент к публичной карте.
- В открытых слоях нет выписки ЕГРН и нет обещания полноты карточки.
- API НСПД недокументирован и может измениться без предупреждения.

## Разработка

```bash
pip install -e ".[dev]"
ruff check src/
pytest tests/unit -v
NSPD_INTEGRATION_TESTS=1 pytest -v
```

Стек: FastMCP, [pynspd](https://pypi.org/project/pynspd/), hishel, shapely. Python 3.10+.

## Лицензия

MIT. Исходный код: [Arseniy Beresnev / aptkzzz](https://github.com/aptkzzz/nspd-mcp).
