# FastAPI Template

Kichik loyihadan boshlab katta loyihagacha o'sadigan FastAPI asosi.

**Ichida:** FastAPI, PostgreSQL (SQLAlchemy 2 async), Alembic, Redis, RabbitMQ, Celery, SMTP, JWT, Google auth, Docker, pytest.

## Ishga tushirish

Faqat Docker kerak.

```bash
make up          # hammasini ishga tushiradi (.envs/.env o'zi yaratiladi)
make superuser   # admin yaratadi
make test        # testlar
make help        # boshqa buyruqlar
```

| Manzil | Nima |
|---|---|
| http://localhost:8000/docs | API hujjati |
| http://localhost:8025 | Mailpit: yuborilgan emaillar |
| http://localhost:15672 | RabbitMQ paneli (app / app) |

## Tuzilma

```
src/
├── main.py              FastAPI ilova
├── api.py               barcha routerlar shu yerda ulanadi
├── models.py            barcha modellar (Alembic uchun)
├── core/                tizim asosi: config, database, redis, celery, xatolar, log
├── common/              umumiy kod: BaseModel, BaseRepository, pagination, rate limit
├── services/            umumiy servislar: jwt, password, cache, email, storage
├── integrations/        tashqi tizimlar: google, smtp
└── apps/                biznes logika, har app alohida papka
    ├── auth/
    ├── category/
    └── file/            fayl yuklash

migrations/   baza migratsiyalari        docker/   Dockerfile, compose, nginx
assets/       email shablonlari          .envs/    .env va .env.example
media/        yuklangan fayllar          tests/    testlar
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

`.envs/.env` da parollar, `JWT_SECRET`, `CORS_ORIGINS`, `FRONTEND_URL`, SMTP va `GOOGLE_CLIENT_ID` ni to'ldiring.

```bash
make prod-up                                        # nginx 80-portda
WEB_CONCURRENCY=4 make prod-up                      # har API konteynerda 4 jarayon
```

- **O'sish:** API va worker'lar sonini oshiring. `beat` doim bitta bo'ladi.
- **Ulanishlar:** `(DB_POOL_SIZE + DB_MAX_OVERFLOW) × API jarayonlari` Postgres `max_connections` (100) dan kam bo'lsin.
- **Bir nechta server:** `media/` ni S3 ga o'tkazing (faqat `services/storage.py` o'zgaradi).
- **HTTPS:** nginx oldiga TLS qo'ying (Cloudflare, Caddy yoki certbot).
