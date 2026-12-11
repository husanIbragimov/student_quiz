# AI generatsiya moduli dizayni

Sana: 2026-12-11. Holat: tasdiqlandi.
**(T)** = buyurtmachi aytgan yoki tanlagan. **(M)** = mening qarorim, tuzatish mumkin.

## 1. Maqsad

O'qituvchi, talaba va abituriyent **(T)** savollarni qo'lda kiritmasdan test oladi: fan yoki prompt beradi, yoki fayl yuklaydi **(T)**. Bu 1-bosqich dizaynidagi "Import" bosqichining o'rnini bosadi **(M)**.

Muvaffaqiyat: user fayl yuklaydi, bir necha daqiqada to'ldirilgan qoralama test oladi, ko'rib chiqib chop etadi.

### Kiradi
- Fan va/yoki prompt bo'yicha yangi savollar **(T)**.
- `.pdf`, `.docx`, `.xlsx`, `.pptx` **(T)**: tayyor savollarni olish yoki matndan yangi savol tuzish.
- Har bir kirgan user uchun ochiq **(T)**. Backend va API.

### Kirmaydi
Frontend ekranlari (keyingi qadam, alohida repo); fayldagi rasmlarni savolga biriktirish; `.doc`, `.xls`, `.ppt`; pullik tarif; chat; modelni o'qitish (fine-tuning).

### Bo'lmasligi kerak
- AI testni o'zi chop etmaydi, chop etilgan testga savol qo'shmaydi.
- Yuklangan faylni boshqa odam ocholmaydi.
- Bitta user yoki ko'p soxta akkaunt cheksiz xarajat qildira olmaydi.

## 2. Yondashuvlar

- **A. Bitta AI oqim: tanlandi (T).** Matnni backend ajratadi, PDF Claude'ga o'zicha boradi. Har xil fayl va skaner PDF tushuniladi. Narxi: har fayl pul turadi.
- **B. Shablon + AI.** Tayyor test importi bepul, lekin fayl shablonga mos bo'lishi shart va ikki xil oqim yoziladi.
- **C. Faylni Claude'ning kod muhiti ochadi.** Bizda kod eng kam, lekin eng sekin va qimmat.

## 3. Oqim

```
POST /ai/generations
   → limit tekshiriladi, fayl yopiq papkaga, qator bazaga (pending)
   → Celery "ai" navbati
        pending → processing      (tranzaksiya yopiladi)
        fayl → matn yoki PDF blok
        Claude → JSON             (baza ulanishi ushlanmaydi)
        sarf yoziladi             (alohida commit)
        tekshiruv → savollar qoralama testga → done
        fayl o'chiriladi          (xato bo'lsa ham)
GET /ai/generations/{id}          (frontend har 3 soniyada so'raydi)
```

Claude chaqiruvi paytida tranzaksiya ochiq turmaydi: baza 60 soniya bo'sh turgan tranzaksiyani uzadi.

## 4. Tuzilma

| Joy | Vazifasi |
|---|---|
| `src/integrations/claude/client.py` | Anthropic SDK: so'rov, javob, token soni, xatolarni bizning kodlarga aylantirish |
| `src/services/documents.py` | DOCX, XLSX, PPTX → matn; PDF sahifalarini sanash |
| `src/apps/ai/` | model, repository, service, router, schemas, tasks, `prompt.md` |

Yangi kutubxonalar: `anthropic`, `python-docx`, `openpyxl`, `python-pptx`, `pypdf`.

Mavjud kodga ta'siri:

| Joy | O'zgarish |
|---|---|
| `questions` | Yangi ustun `ai_note` (5-bo'lim); `QuestionOut` da chiqadi |
| `QuizService._save_question` | Muallif savolni saqlasa, `ai_note` tozalanadi |
| `storage.py` | `.pptx` turi va `media/` dan tashqaridagi papkaga saqlash |
| `celery.py` | `ai` navbati, yangi tasklar |
| `compose` | `worker-ai` xizmati; `private` volume `api` va `worker-ai` da. nginx uni ko'rmaydi |

Umumiy `/file/upload` o'zgarmaydi; generatsiya fayli alohida yo'ldan keladi.

## 5. Ma'lumot

**ai_generations**: `user_id` (user o'chsa, qator qoladi va bo'sh bo'ladi), `quiz_id?`, `category_id?`, `prompt`, `count`, `language`, `file_path?`, `file_name?`, `status` (`pending` | `processing` | `done` | `failed`), `error_code?`, `created_count`, `skipped_count`, `model?`, `input_tokens`, `output_tokens`, `cost_usd`.

**questions.ai_note** (bo'sh bo'lishi mumkin):

| Qiymat | Ma'nosi |
|---|---|
| bo'sh | Muallif yozgan yoki faylda javobi bilan tayyor turgan |
| `generated` | Savolni AI tuzgan |
| `completed` | Savol fayldan, javob yoki variantlarni AI qo'shgan |
| `image_missing` | Fayldagi savol rasmga tayanadi, rasmni muallif qo'yishi kerak |

Bir nechtasi to'g'ri kelsa, `image_missing` ustun turadi. `ai_note` chop etishga to'siq emas, lekin muallifga ko'rinadi **(M)**. Yechuvchiga yuborilmaydi.

## 6. Savol tuzish qoidalari

- **Fayl turini AI aniqlaydi.** Tayyor savollar bo'lsa, o'zgartirmasdan oladi; oddiy matn bo'lsa, yangi savol tuzadi. Prompt ustun: "shunga o'xshash yangi savollar tuz" deyilsa, yangisini tuzadi **(M)**.
- **Son:** yangi savollar 1–50, standart 20. Fayldagi tayyorlari 200 tagacha **(M)**.
- **Javob:** faylda belgilangan bo'lsa (kalit, `+`, `*`, qalin, rangli), o'sha olinadi. Belgilanmagan bo'lsa AI tanlaydi: `completed`.
- **Faqat savol va javob** bo'lsa (variantsiz), AI uchta noto'g'ri variant qo'shadi: `completed`.
- **Yangi savol:** 4 variant, bitta to'g'ri javob, to'g'ri javobning o'rni kod tomonidan aralashtiriladi **(M)**.
- **Til:** `language` (uz, ru, en; standart: userning tili). Fayldagi tayyor savollar tarjima qilinmaydi.
- **Formula:** `$...$` ichida LaTeX. Word formulalari (OMML) matnga XML holida qo'shiladi, Claude uni LaTeX qiladi. Eski MathType obyektlari o'qilmaydi.
- **Fan:** faqat kategoriya berilsa, savollar uning nomi va tavsifi bo'yicha tuziladi. Yangi test shu kategoriyaga tushadi.
- **Test nomi:** AI taklif qiladi, 200 belgidan oshmaydi.

Claude javobi Pydantic sxema bo'yicha keladi, keyin har savol mavjud `QuestionIn` va `question_problems` dan o'tadi. O'tmagani tashlanadi va `skipped_count` ga qo'shiladi. Bitta ham yaroqli savol qolmasa: `no_questions`, test yaratilmaydi.

`quiz_id` berilsa savollar shu **qoralama** testning oxiriga qo'shiladi (test qulflanadi, 200 talik chegara saqlanadi, sig'magani `skipped_count` ga). Saqlash paytida test o'chirilgan yoki chop etilgan bo'lsa, savollar yangi qoralamaga yoziladi **(M)**.

## 7. API

Hammasi `/api/v1/ai` ostida, token talab qiladi.

| Yo'l | Vazifa |
|---|---|
| `POST /generations` | `multipart/form-data`: `file?`, `prompt?` (2000 belgigacha), `category_id?`, `quiz_id?`, `count`, `language?`. `file`, `prompt`, `category_id` dan kamida bittasi shart. Javob: 202 |
| `GET /generations/{id}` | Holat; tayyor bo'lsa `quiz_id`. Birovniki: 404 |
| `GET /generations` | O'z generatsiyalari, sahifalab |
| `GET /limits` | Bugun nechta qoldi |

Darhol qaytadigan xatolar: `daily_limit` (429), `generation_in_progress` (409), `quiz_published` (409), `invalid_file` (422), `ai_unavailable` (503: kalit yo'q, kunlik byudjet tugagan yoki navbat ishlamayapti).

Keyin `error_code` da chiqadiganlari: `file_unreadable` (buzilgan, parolli), `file_too_long`, `no_questions`, `refused`, `ai_failed`, `interrupted`.

## 8. Claude

- SDK: rasmiy `anthropic`, sinxron klient, strukturali javob, oqim (streaming) bilan.
- Model `.env` dan almashadi **(T)**: `AI_MODEL`, hozircha `claude-haiku-5-5` **(T)**. Narxlari ham `.env` da (`AI_INPUT_PRICE`, `AI_OUTPUT_PRICE`, 1M token uchun dollar) va model bilan birga o'zgartiriladi. Kod har qanday joriy Claude modelida ishlashi kerak; boshqa kompaniya modellari kirmaydi.
- Haiku 5.5 da kirish 100 ming tokendan oshsa narx 5 baravar ($0.50 / $2.50): `cost_usd` buni hisobga oladi.
- Javob to'liq kelmasa (`max_tokens`), kesilgan natija saqlanmaydi: `ai_failed`. Vaqtinchalik tarmoq xatolarini SDK o'zi qayta urinadi.
- Xavfsizlik filtri rad etsa: `refused`. Zaxira model (`fallbacks`) Haiku 5.5 da yo'q; `.env` da uni qo'llaydigan model tanlansa, yoqiladi **(M)**.
- Claude'ga vosita (tool) berilmaydi, fayl matni "ma'lumot" deb belgilanadi: fayl ichidagi buyruq faqat yuklagan odamning qoralamasiga ta'sir qila oladi.
- Userning ismi, Telegram ID si yoki emaili yuborilmaydi.

## 9. Himoya va limitlar

| Narsa | Qiymat **(M)** | Sozlama |
|---|---|---|
| Userga kuniga | 5 ta (Toshkent vaqti), admin uchun cheksiz | `AI_DAILY_LIMIT` |
| Bir vaqtda | userga 1 ta | |
| Butun tizimga kuniga | $20 | `AI_DAILY_BUDGET_USD` |
| Fayl | 20 MB | `MAX_FILE_MB` |
| PDF | 100 sahifa | `AI_MAX_PDF_PAGES` |
| DOCX, XLSX, PPTX matni | 200 000 belgi | `AI_MAX_CHARS` |

- Xato bo'lgan generatsiya, Claude'ga pul ketmagan bo'lsa, limitga kirmaydi. User qatori qulflanadi: bir vaqtda kelgan so'rovlar limitni aylanib o'tolmaydi.
- Kunlik byudjet taxminiy to'siq: ishlab turgan generatsiyalar undan biroz oshirishi mumkin.
- Uzun fayl jimgina kesilmaydi: `file_too_long`.
- Arxiv bomba: OOXML ochilgandagi hajmi 200 MB dan oshsa, o'qilmaydi.
- Task vaqti 20 daqiqagacha. Worker yiqilib, task qayta kelsa, Claude ikkinchi marta chaqirilmaydi: `interrupted`.
- Beat har 10 daqiqada 30 daqiqadan ko'p qotib qolganlarni `interrupted` qiladi va fayllarini o'chiradi.

Taxminiy narx, Haiku 5.5 (o'lchanmagan): 20 ta yangi savol 1 sentdan kam; 50 sahifali PDF bilan $0.01–0.10. Haqiqiysi `cost_usd` da ko'rinadi.

## 10. Tekshirish

- **pytest**, Claude soxta klient bilan (pul sarflanmaydi): limitlar va bir vaqtda kelgan so'rovlar, birovning generatsiyasi va testi, har fayl turi, buzilgan va uzun fayl, yaroqsiz savolni tashlash, to'liq kelmagan javob, rad etish, task takrori, fayl o'chishi, `ai_note` hayoti va yechuvchiga chiqmasligi.
- **Qo'lda, haqiqiy kalit bilan:** har fayl turidan bittadan, jumladan skaner PDF va formulali DOCX.

## 11. Ega qilishi kerak

- `.envs/.env` ga `ANTHROPIC_API_KEY`.
- Maxfiylik matniga: yuklangan fayl va promptlar Anthropic'ga yuboriladi. Ilovaning admin bo'limida tahrirlanadi.

## 12. Quruvchiga qoldirilgan

Prompt matni, JSON sxema tafsilotlari, indekslar, `effort` darajasi, kutubxona versiyalari.
