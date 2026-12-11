# Student Quiz: backend

Talaba va abituriyentlar test tuzadigan, ulashadigan va yechadigan Telegram Mini App. Frontend alohida repoda: `../student-quiz-frontend`.

**Ichida:** FastAPI, PostgreSQL (SQLAlchemy 2 async), Alembic, Redis, RabbitMQ, Celery, Docker, pytest.

## Ishga tushirish

Faqat Docker kerak.

```bash
make up          # hammasini ishga tushiradi (.envs/.env o'zi yaratiladi)
make test        # testlar
make help        # boshqa buyruqlar
```

| Manzil | Nima |
|---|---|
| http://localhost:8000/docs | API hujjati |
| http://localhost:8025 | Mailpit: yuborilgan emaillar |
| http://localhost:15672 | RabbitMQ paneli (app / app) |

## Botni ulash

1. `.envs/.env` da to'ldiring:
   - `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`: @BotFather dan
   - `TELEGRAM_WEBHOOK_SECRET`: `openssl rand -hex 32`
   - `FRONTEND_URL`: `https://<domen>/dashbot/`
2. Frontendni ishga tushiring: `../student-quiz-frontend` da `make site`. Domen 3000-portga qarasin.
3. `make up`, keyin `make webhook url=https://<domen>`.
4. Botga `/start` yozing va ilovani bir marta oching, keyin admin bo'ling: `make admin tg=<Telegram ID>`.

@BotFather da botning Main Mini App manzilini `FRONTEND_URL` ga qo'ying: ulashilgan havolalar ilovani shu orqali ochadi.

## Asosiy qoidalar

- **Natijani faqat yechgan odam ko'radi**, test muallifi ham ko'rmaydi.
- **Yechish paytida to'g'ri javob yuborilmaydi**: u faqat yakunlangan urinishda chiqadi.
- **Baho:** 86% dan 5, 71% dan 4, 56% dan 3, pasti 2 (`GRADE_LIMITS`). Bir nechta javobli savolda hammasi to'g'ri belgilansa ball beriladi.
- **Urinish testning nusxasini saqlaydi**: muallif testni o'zgartirsa, eski natijalar o'zgarmaydi.
- **Qo'llanma, shartlar va maxfiylik matnlari** bazada, ilovaning admin bo'limida tahrirlanadi. Ommaga ochishdan oldin `[ega nomi]` va `[aloqa]` ni to'ldiring.

## Tuzilma

```
src/
├── main.py              FastAPI ilova
├── api.py               barcha routerlar shu yerda ulanadi
├── models.py            barcha modellar (Alembic uchun)
├── core/                tizim asosi: config, database, redis, celery, xatolar, log
├── common/              umumiy kod: BaseModel, BaseRepository, pagination, rate limit
├── services/            umumiy servislar: jwt, password, cache, email, storage
├── integrations/        tashqi tizimlar: telegram, google, smtp, claude
└── apps/                biznes logika, har app alohida papka
    ├── auth/            Telegram orqali kirish, taklif havolalari
    ├── telegram/        bot: webhook va /start
    ├── quiz/            test tuzish, umumiy ro'yxat, moderatsiya
    ├── attempt/         yechish, baho, tarix, yulduzcha
    ├── ai/              AI bilan test tuzish
    ├── content/         qo'llanma va huquqiy matnlar
    ├── category/        fanlar
    └── file/            fayl yuklash

migrations/   baza migratsiyalari        docker/   Dockerfile, compose, nginx
assets/       email shablonlari          .envs/    .env va .env.example
media/        yuklangan fayllar          tests/    testlar
private/      AI uchun yuklangan fayllar (ommaga ochiq emas)
```

### So'rov yo'li

```
router  →  service  →  repository  →  PostgreSQL
(HTTP)     (biznes)    (so'rovlar)
              ↓
   services/ va integrations/ (jwt, cache, email, google)
```

- **router** faqat so'rovni qabul qiladi va javob qaytaradi.
- **service** biznes qoidalar; `commit` faqat shu yerda.
- **repository** faqat bazaga so'rovlar.

Import bir tomonga qaraydi: `apps → services → integrations → common → core` (`integrations/google` keshni `services` dan oladi).

## Yangi app qo'shish (masalan, `product`)

1. `src/apps/category/` papkasidan nusxa olib, `product/` qiling.
2. Modelni `src/models.py` ga, routerni `src/api.py` ga qo'shing.
3. Celery task bo'lsa, `src/core/celery.py` dagi `include` ga qo'shing.
4. `make migration m="add product"`, faylni o'qib chiqing, keyin `make migrate`.

## Tayyor vositalar

```python
# Kesh: Redis o'chsa ham ilova ishlayveradi
cache = Cache("product", ttl=300)
await cache.get_or_set("key", ProductOut, load)
await cache.clear()

# Email: navbatga qo'yadi, Celery yuboradi (commit'dan keyin chaqiring)
await queue_email("a@b.uz", "Mavzu", "verify_email.html", full_name="Ali", link="...")

# Google
google_user = await google_client.verify_id_token(id_token)


# Yangi HTTP integratsiya
class SmsClient(BaseClient):
    base_url = "https://sms.example.com"

    async def send(self, phone: str, text: str) -> dict:
        return await self.request("POST", "/send", json={"phone": phone, "text": text})


# Biznes xatosi: JSON javobga o'zi aylanadi
raise NotFoundError("Mahsulot topilmadi")
```

**Qaysi fon vazifa?** Kichik va yo'qolsa zarari yo'q ish: `BackgroundTasks`. Muhim yoki og'ir ish: Celery.

## Fayl yuklash

`POST /api/v1/file/upload` (login kerak, `multipart/form-data`): `file` va `folder` (`images`, `avatars`, `documents`).

```json
{
  "id": 1,
  "path": "/media/images/20261211_113305_123456.png",
  "original_name": "rasm.png",
  "size": 20480,
  "created_at": "2026-12-11T11:33:05.130000Z"
}
```

Fayl nomi yuklangan vaqtga (UTC) almashtiriladi. Yangi papka: `src/apps/file/` dagi `Folder` va `ALLOWED_TYPES` ga qo'shing.

## AI bilan test tuzish

`.envs/.env` da `ANTHROPIC_API_KEY` ni to'ldiring ([kalit olish](https://platform.claude.com/settings/keys)) va `make up` qiling. Kalitsiz faqat shu bo'lim ishlamaydi.

`POST /api/v1/ai/generations` (login kerak, `multipart/form-data`): `file` (PDF, DOCX, XLSX, PPTX), `prompt`, `category_id` dan kamida bittasi. Qo'shimcha: `quiz_id` (qoralamaga qo'shish), `count` (1–50), `language`. Javobdagi `id` bilan `GET /api/v1/ai/generations/{id}` ni har 3 soniyada so'rang: `done` bo'lsa, `quiz_id` qoralama testni ko'rsatadi.

- **Model:** `AI_MODEL`. Almashtirganda narxlarni (`AI_INPUT_PRICE`, `AI_OUTPUT_PRICE`, `AI_LONG_PROMPT_TOKENS`) ham o'zgartiring: kunlik byudjet shu narxlar bilan hisoblanadi.
- **Limit:** userga kuniga `AI_DAILY_LIMIT` ta (admin uchun cheksiz), hammaga birga `AI_DAILY_BUDGET_USD` dollar.
- **Tekshirish muallifda:** AI tuzgan yoki to'ldirgan savolda `ai_note` turadi, muallif saqlagach yo'qoladi.
- **Maxfiylik:** fayl va promptlar Anthropic'ga yuboriladi, buni maxfiylik matnida yozing. Fayl generatsiyadan keyin o'chiriladi.

## Tezlik va xotira himoyasi

| Muammo | Himoya |
|---|---|
| N+1 so'rov | relationship `lazy="raise"`, testda so'rovlar soni tekshiriladi |
| Ulanish qolib ketishi | session so'rov bilan yopiladi, shutdown'da hamma client yopiladi |
| Osilib qolgan so'rov | 15 s `statement_timeout`, HTTP clientda 10 s timeout |
| Sekin so'rov | 300 ms dan oshsa log'ga yoziladi |
| Sekin qidiruv | trigram indeks, sahifada ko'pi bilan 100 ta yozuv |
| Memory leak | Celery jarayoni har 500 task yoki 300 MB da yangilanadi |
| Event loop bloklanishi | parol hash va navbatga yozish alohida thread'da |

## Production

`.envs/.env` da parollar, `JWT_SECRET`, `CORS_ORIGINS`, `FRONTEND_URL`, `TELEGRAM_*`, `ANTHROPIC_API_KEY` ni to'ldiring. Frontend reposi yonma-yon tursin (boshqa joyda bo'lsa: `FRONTEND_DIR`).

```bash
make prod-up                                        # nginx 80-portda
WEB_CONCURRENCY=4 make prod-up                      # har API konteynerda 4 jarayon
```

- **O'sish:** API va worker'lar sonini oshiring. `beat` doim bitta bo'ladi.
- **Ulanishlar:** `(DB_POOL_SIZE + DB_MAX_OVERFLOW) × API jarayonlari` Postgres `max_connections` (100) dan kam bo'lsin.
- **Bir nechta server:** `media/` ni S3 ga o'tkazing (faqat `services/storage.py` o'zgaradi).
- **HTTPS:** nginx oldiga TLS qo'ying (Cloudflare, Caddy yoki certbot).
