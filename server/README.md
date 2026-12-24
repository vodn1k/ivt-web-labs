# Серверные веб-технологии, логин 1153319

Node HTTP сервис для практических заданий 1–4, маршрутизации, PNG, gzip, RSA и записи в MongoDB. HTTP доступ предназначен для локальной проверки. Публичный HTTPS обеспечивает внешний reverse proxy или туннель.

## Запуск

Требуется Node 20 или новее. Из этой папки:

```sh
npm ci --ignore-scripts
npm test
npm start
```

По умолчанию слушает `127.0.0.1:3000`. Переменные `HOST` и `PORT` позволяют изменить адрес. Для туннеля направьте HTTPS origin на `http://127.0.0.1:3000`, сохранив пути и тела запросов. Сертификаты приложение не создаёт.

## Маршруты

| Метод | Путь | Результат |
|---|---|---|
| GET | / | Текст 1153319 |
| GET | /login/ и /login | Текст 1153319 |
| GET | /sample/ | Обычная функция `function task(x){return x*this*this;}` |
| POST | /size2json/ | multipart файл image, PNG, JSON с width и height |
| OPTIONS | любой | CORS preflight, 204 |

Все ответы содержат `X-Author: 1153319`, `Access-Control-Allow-Origin: *`, `Access-Control-Allow-Methods: *`. Текстовые ответы имеют `Content-Type: text/plain; charset=UTF-8`.

Обычная функция в `/sample/` использует динамическое значение this: `task.call(3, 4)` даёт 36. Стрелочная функция здесь была бы неверной.

## Проверка fixture

```sh
curl -i http://127.0.0.1:3000/login/
curl -i -F image=@fixtures/3x2.png http://127.0.0.1:3000/size2json/
```

Ожидаемый JSON: `{"width":3,"height":2}`. Проверка принимает реальный файл независимо от имени и заявленного MIME, проверяет сигнатуру PNG, размеры, декодирование и CRC. Максимум 8 MiB и 16 мегапикселей. Повреждённый PNG, отсутствие image и лишний файл возвращают 400; неподходящий Content-Type возвращает 415; слишком большой файл возвращает 413; неверный HTTP метод возвращает 405; неизвестный маршрут возвращает 404.

`node --test` поднимает настоящий HTTP сервер на свободном локальном порту и закрывает его после каждого теста. Проверяются логин, CORS, выполнение кода sample с this, OPTIONS, настоящий multipart PNG, повреждённый файл, отсутствие файла, неверный Content-Type, метод и маршрут.

`server.js` отвечает за запуск, `src/routes.mjs` за маршруты. Модули дополнительных заданий подключаются отдельно. package-lock.json фиксирует зависимости. 

## Дополнительные задания

| Метод | Путь | Результат |
|---|---|---|
| GET | /promise/ | Код task(x): Promise с yes при x<18, отклонение no иначе |
| GET | /fetch/ | Один input#inp, button#bt, fetch по клику, без form |
| Любой | /result4/ | JSON message, x-result из X-Test, x-body с исходным телом |
| GET | /DDMMYY | Сегодняшняя дата по Europe/Moscow, JSON date в DD-MM-YYYY и login |
| GET | /api/rv/abc | Строка из a-z в обратном порядке |
| GET | /makeimage?width=100&height=200 | Белый PNG указанного размера |
| POST | /zipper | Multipart файл с именем поля file, ответ result.gz |
| POST | /decypher | Multipart файлы key и secret, расшифрованный UTF-8 текст |
| POST | /insert/ | URL-encoded login,password,URL; запись в MongoDB users |
| GET | /?user=Бильбо | HTML h1 с приветствием и экранированием имени |

Имя поля `file` проверено по публичной форме https://kodaktor.ru/g/zipper_form. gzip выполняет встроенный node:zlib. Для /decypher ключ RSA PEM, secret как бинарный RSA шифротекст либо Base64; используется стандартное RSA OAEP SHA-1, поскольку публичная форма не указывает другой padding. Неверные ключи и шифротексты дают 400.

Mongo helper разрешает учебный сервер kodaktor.ru:27017, блокирует произвольные адреса и системные БД. Форма передаёт Mongo URI в URL. В логах URI и пароль не печатаются. Зафиксирован mongodb 3.7.4 для совместимости старого wire protocol. Проверки helper используют подставленный клиент; подключение к реальной БД и запись учебных данных не выполнялись. Маршрут проверен по настоящему HTTP с подставленным writer.

Для /result4/ OPTIONS намеренно возвращает тот же JSON, статус 200 и CORS. На остальных путях OPTIONS возвращает 204. Заголовок Access-Control-Allow-Headers разрешает x-test, ngrok-skip-browser-warning, Content-Type, Accept и Access-Control-Allow-Headers.

## Yandex Cloud API Gateway

Требование размещения через Yandex Cloud API Gateway пока не выполнено. Платные ресурсы не создавались. Подготовлены `yandex-handler.mjs` и `yandex-gateway.yaml`.

Для отдельного развёртывания подготовьте ZIP с исходниками, package.json и package-lock.json, без node_modules, .tools и тестовых артефактов. Создайте Cloud Function с поддерживаемым Node runtime и точкой входа `yandex-entry.handler` (CommonJS оболочка вызывает ESM адаптер), установкой зависимостей из package.json. Назначьте сервисному аккаунту API Gateway право вызвать функцию. Замените оба REPLACE идентификатора в YAML и создайте gateway по этой спецификации. После публикации проверьте HTTPS /login и /?user=Бильбо. Фактическая совместимость выбранного runtime и синтаксиса конфигурации требует проверки в аккаунте при развёртывании; этого здесь не делали.

Тест страницы /fetch/ выполняет её script в node:vm с минимальным DOM и подставленным fetch. Дополнительно 09.11.2026 страница проверена в настоящем Google Chrome: по клику запрос к /login/ записал 1153319 в input, на странице один input, одна кнопка и нет form. Для даты тестируется переход календарного дня в Москве. PNG проверяется повторным декодированием, gzip проверяется gunzip roundtrip.

Финальный запуск node --test 09.11.2026: 25 тестов прошли, 0 ошибок. Успешная проверка Moodle не заявляется. Папки .tools и node_modules в архив не входят; на другом компьютере требуется стандартная установка Node с npm.

Конфигурация Cloud Functions сверена с [официальным описанием integration](https://yandex.cloud/en/docs/api-gateway/concepts/extensions/cloud-functions) и [обработчика Node.js](https://yandex.cloud/en/docs/functions/lang/nodejs/handler). Для gateway явно выбран payload_format_version 1.0. Сервисному аккаунту нужна роль functions.functionInvoker на функцию.
