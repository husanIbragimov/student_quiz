# Student Quiz: 1-bosqich (Asos) dizayni

Sana: 2026-12-11. Holat: tasdiqlandi.
**(T)** = buyurtmachi aytgan yoki tanlagan. **(M)** = mening qarorim, tuzatish mumkin.

## 1. Maqsad

Talabalar va abituriyentlar o'rgangan bilimidan test tuzadi va uni qog'oz qilib tarqatish o'rniga online yechishadi **(T)**. Asosiy yo'l: **tuz → ulash → yech**.

Muvaffaqiyat: odam Telegramdan chiqmay test tuzadi, havolasini yuboradi; do'sti havolani bosib, ro'yxatdan o'tmasdan yechadi va natijasini darhol ko'radi.

### Bosqichlar
| # | Bosqich | Nima kiradi |
|---|---|---|
| **1** | **Asos (shu hujjat)** | Telegram login, test tuzish/yechish, formula editori, ulashish, referal, tarix, rate, til, mavzu, qo'llanma, huquqiy sahifalar |
| 2 | Import | PDF, DOCX, Excel shablon |
| 3 | Jonli sessiya | Kod, boshlanish vaqti, 5/1 daqiqalik eslatma, jonli reyting, top 3 |
| 4 | Tarif va to'lov | Bepul muddat, premium/ultra, Click/Payme/Uzum |

Har bosqich o'z dizayni va rejasiga ega bo'ladi.

### 1-bosqichga kirmaydi
2–4-bosqichlar; testga vaqt cheklovi; savol yoki variantlarni aralashtirish; testga birgalikda mualliflik.

### Bo'lmasligi kerak
- Muallif kim yechgani, bahosi yoki xatolarini ko'rmaydi **(T)**. API ham bunday ma'lumotni bermaydi.
- To'g'ri javoblar test yakunlanmaguncha yechuvchiga yuborilmaydi.
- Formula yozish uchun LaTeX bilish talab qilinmaydi.

## 2. Yondashuvlar

- **A. React Mini App + hozirgi FastAPI — tanlandi (T).** Editor va jonli reyting qulay ishlaydi. Narxi: loyihada TypeScript ham bo'ladi.
- **B. FastAPI chizadigan sahifalar (Jinja + JavaScript).** Boshlash tez, lekin eng muhim joylar (editor, jonli bellashuv) baribir ko'p JavaScript talab qiladi.

## 3. Arxitektura

```
Telegram ──► nginx ─┬─ /            React (statik)
                    ├─ /media/      rasmlar
                    └─ /api, /health ► FastAPI ► PostgreSQL / Redis
Telegram webhook ──► /api/v1/telegram/webhook
```

- Frontend alohida repoda **(T)**: `../student-quiz-frontend`. React, TypeScript, Vite, React Router, TanStack Query, i18next, MathLive **(M)**.
- Backend shablon tartibida (`router → service → repository`). Yangi applar: `quiz`, `attempt`, `content`, `telegram`. Login va referal `auth` ichida.
- Bot: webhook va mavjud `BaseClient` orqali; alohida bot jarayoni ham, yangi kutubxona ham kerak emas **(M)**. `/start` Mini App tugmasini yuboradi. Webhook `X-Telegram-Bot-Api-Secret-Token` bilan tekshiriladi.
- Sozlamalar: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_BOT_USERNAME`, `TELEGRAM_WEBHOOK_SECRET`.
- Mini App'ning hamma sahifalari `/dashbot/` bilan boshlanadi, bot domen orqali ulanadi **(T)**. Kompyuterda Node yo'q, shuning uchun frontend Docker ichida ishga tushadi va yig'iladi.

### Hozirgi kodga ta'siri
| Joy | O'zgarish |
|---|---|
| `users.email` | Majburiy emas bo'ladi; `UserOut.email` ham |
| `delete_unverified_users` | Telegram userlar `is_verified=true` bilan yaratiladi, aks holda 7 kunda o'chib ketadi |
| `RateLimit` | IP bo'yicha ishlaydi; mobil internetda ko'p odam bitta IP'da, shuning uchun login qilganlarda user bo'yicha |
| Email/Google login | Qoladi, admin uchun |
| `category` | Testning fani sifatida qayta ishlatiladi |

## 4. Kirish va referal

`POST /auth/telegram` `initData` ni oladi. Server bot tokeni bilan HMAC imzoni va `auth_date` 1 soatdan eski emasligini tekshiradi, userni `telegram_id` bo'yicha topadi yoki yaratadi va mavjud `TokenPair` ni qaytaradi. Tokenlar faqat xotirada; ilova qayta ochilsa yangi `initData` bilan kiradi. Bir vaqtda ikki birinchi kirish bitta user yaratadi.

`users` ga qo'shiladi: `telegram_id` (bigint, unique), `username`, `language`, `theme`, `referral_code` (unique), `referred_by_id`.

Havolalar:
- taklif: `t.me/<bot>?startapp=r_<referalkod>`
- test: `t.me/<bot>?startapp=t_<testkod>_<referalkod>`

Qoidalar: test orqali kirgan yangi user ham referal hisoblanadi **(T)**, hisob havolani **ulashgan odamga** yoziladi, u muallif bo'lmasa ham **(M)**. Havolada referal kod bo'lmasa, muallifga. Faqat yangi userga, bir marta; o'zini taklif qilib bo'lmaydi. Kod faqat imzolangan `start_param` dan olinadi. Profilda "taklif qilganlarim: N" ko'rinadi. Mukofot 4-bosqichda hal qilinadi.

## 5. Test

### Ma'lumot
- **quizzes**: `code`, `author_id`, `title`, `description`, `category_id?`, `visibility` (`link` | `public`), `status` (`draft` | `published`), `is_hidden`, `deleted_at`
- **questions**: `quiz_id`, `position`, `text`, `image_id?`
- **options**: `question_id`, `position`, `text`, `image_id?`, `is_correct`

### Qoidalar
- Har kim test tuza oladi **(T)**. Savolda ham, variantda ham bittadan rasm bo'lishi mumkin **(M)**.
- Qoralama to'liq bo'lmasligi mumkin (import qilingan, javobi belgilanmagan savollar uchun ham kerak). Har savol alohida saqlanadi.
- Chop etish uchun: nom, 1–200 savol, har savolda 2–10 variant, kamida 1 to'g'ri javob, har variantda matn yoki rasm **(M)**. Chop etilgan testda ham bu shartlar buzilmaydi.
- `link`: faqat havolasi borlar ochadi. `public`: global ro'yxatda nomi bo'yicha qidiriladi, fan bo'yicha filtrlanadi. Standart: `link` **(M)**.
- O'chirish yumshoq: havola ishlamaydi, yechganlarning tarixi qoladi. Admin nomaqbul testni yashiradi.

## 6. Formula editori

Har qanday murakkab formulani vizual yozish mumkin **(T)**. Savol va variant matnida ishlaydi.

```
Savol: Hisoblang  ∫₀¹ x²√(1−x) dx = [?]
┌─────────────────────────────────────────┐
│ [Algebra] [Analiz] [Geometriya] [Kimyo]   │
│  a/b   √▢   ▢ⁿ   ∫   Σ   lim   ▦ matritsa   │
│ [LaTeX]                         [Tayyor]  │
└─────────────────────────────────────────┘
```

- `ƒx` tugmasi MathLive oynasini ochadi; matndagi formula bosilsa, qayta tahrirlanadi.
- Saqlanishi: oddiy matn, formula `$...$` ichida LaTeX; haqiqiy dollar `\$`. Excel va DOCX import ham shu formatga yozadi.
- Ko'rsatish ham MathLive'da, editorda va testda bir xil ko'rinadi. Uzun formula gorizontal suriladi.
- LaTeX rejimi tugmasi yo'q formulalar uchun, jumladan kimyo `\ce{...}`.
- Xato formula saqlanmaydi. Matn React tugunlari sifatida chiqadi; server `\href`, `\url` va `\html*` buyruqlarini rad etadi (XSS).
- Cheklov: struktura chizmalari (benzol halqasi) LaTeX formula emas, rasm qilib qo'yiladi.

**Qabul namunalari** (Android va iOS'da yozilishi, saqlanishi va to'g'ri ko'rinishi shart): kvadrat tenglama yechimi; ichma-ich kasr va ildiz; karrali aniq integral; yig'indi va limit; 3×3 matritsa; tenglamalar sistemasi; bo'lakli funksiya; vektor va burchak; `2H_2 + O_2 → 2H_2O`; ionli muvozanat reaksiyasi.

Eng katta texnik xavf: MathLive klaviaturasining Telegram ichida (ayniqsa iOS) ishlashi. Rejada **birinchi** tekshiriladi.

## 7. Yechish va natija

**attempts**: `quiz_id`, `user_id`, `status`, `snapshot`, `answers`, `correct_count`, `total`, `percent`, `grade`, `started_at`, `finished_at`.

- Boshlanganda savollarning nusxasi (`snapshot`) olinadi: muallif keyin o'zgartirsa ham natija va tarix buzilmaydi.
- Har javob darhol saqlanadi; ilova yopilsa, davom ettiriladi. Bitta testda userning bitta tugallanmagan urinishi bo'ladi; tugagach cheksiz qayta yechish mumkin **(M)**.
- Bir nechta to'g'ri javobli savolda "bir nechta javob" yozuvi turadi, nechtaligi aytilmaydi.
- Ball faqat barcha to'g'ri variant belgilanib, ortiqchasi belgilanmasa beriladi. Javobsiz savol xato hisoblanadi, yakunlashdan oldin ogohlantiriladi.
- Foiz = to'g'ri / jami, butunga yaxlitlanadi. Baho **(M)**: 86–100 → 5, 71–85 → 4, 56–70 → 3, 0–55 → 2. Chegaralar backend sozlamasida.

```
┌──────────────────────────┐
│           5              │
│      92% · 23/25         │
│  Testni baholang ☆☆☆☆☆   │
│ [Xatolarim] [Qayta yechish]│
│       [Ulashish]         │
└──────────────────────────┘
```

- **Rate:** 1–5 yulduz, testni tugatgan user, bitta testga bitta, o'zgartirsa bo'ladi; muallif o'z testiga bera olmaydi. Test kartasida o'rtacha va soni, kim qo'ygani ko'rinmaydi.
- **Tarix:** userning o'z urinishlari; har biri ochilib, javoblari va to'g'ri javoblar ko'rinadi. Boshqa userning urinishi so'ralsa 404.

## 8. Ekranlar

Pastki menyu: **Global · Testlarim · Tarix · Profil**. Test havolasi to'g'ridan-to'g'ri test sahifasini ochadi (nomi, savollar soni, rate, "Boshlash").

Profil: til (uz lotin / ru / en), mavzu (system / light / dark), referal havola va son, qo'llanma, Terms of Use, Privacy Policy.

- Birinchi til Telegram tilidan, noma'lum bo'lsa uz. `system` mavzu Telegram mavzusiga ergashadi. Tanlov serverda saqlanadi. Test matni tarjima qilinmaydi.
- Xatolar kod bo'yicha uch tilda ko'rsatiladi.

## 9. Qo'llanma, huquqiy sahifalar, admin

**content_pages**: `kind` (`guide` | `terms` | `privacy`), `position`, uch tilda `title` va `body` (Markdown, HTML'siz). Qo'llanmada har modul alohida yozuv va ma'lumot backenddan keladi **(T)**.

Boshlang'ich matnlarni men yozaman. Terms va Privacy ochiq ishga tushirishdan oldin ega nomi, aloqa ma'lumoti va yurist ko'rigi bilan to'ldiriladi.

Production'da API hujjati yopiq, shuning uchun `is_superuser` userga Mini App ichida kichik admin bo'limi chiqadi: sahifalar, fanlar, testni yashirish **(M)**. Admin huquqi `make admin tg=<telegram_id>` bilan beriladi.

## 10. API

Hammasi `/api/v1` ostida; login va webhookdan tashqarisi token talab qiladi.

| Yo'l | Vazifa |
|---|---|
| `POST /auth/telegram` | Kirish |
| `GET/PATCH /users/me` | Profil, til, mavzu, referal soni |
| `GET /quizzes`, `GET /quizzes/my` | Global va o'z testlarim |
| `POST /quizzes`, `GET/PATCH/DELETE /quizzes/{id}` | Muallif: test |
| `POST /quizzes/{id}/publish` | Chop etish |
| `POST /quizzes/{id}/questions`, `PUT/DELETE /questions/{id}` | Savol variantlari bilan birga |
| `PUT /quizzes/{id}/questions/order` | Tartib |
| `GET /quizzes/by-code/{code}` | Yechuvchi uchun sahifa |
| `POST /quizzes/by-code/{code}/attempts` | Boshlash yoki davom ettirish |
| `GET /attempts`, `GET /attempts/{id}` | O'z tarixi |
| `PUT /attempts/{id}/answers/{question_id}` | Javob |
| `POST /attempts/{id}/finish` | Yakunlash (takrori xuddi shu natijani beradi) |
| `PUT /quizzes/{id}/rating` | Rate |
| `GET /content/{kind}` | Qo'llanma, huquqiy sahifalar |
| `/admin/...` | Admin bo'limi |

Muallifga testni tahrirlash uchun javoblar bilan, boshqalarga javoblarsiz alohida sxema qaytadi.

O'chirilgan user: urinishlari o'chadi, testlari muallifsiz qoladi.

## 11. Tekshirish

- **pytest:** initData imzosi (soxta, eskirgan), referal qoidalari, ball va baho chegaralari, javob sizib chiqmasligi, birovning urinishiga kirish, snapshot saqlanishi, chop etish shartlari, rate qoidalari.
- **vitest:** `$...$` matnini ajratish, editor holatlari.
- **Qo'lda:** Telegramning Android va iOS ilovalarida asosiy yo'l va formula namunalari. Buning uchun test boti va HTTPS manzil kerak.
- CI'ga frontend lint, test va build qo'shiladi.

## 12. Keyingi bosqichlar uchun ma'lum narsalar

- **Import:** PDF/DOCX o'qilib qoralama yaratiladi, user to'g'ri javoblarni belgilaydi; Excel namunasi yuklab olinib, to'ldirib qaytariladi **(T)**. Word formulalari tahrirlanadigan, PDF'dagilari rasm.
- **Jonli sessiya:** reytingda ism, o'rin va ball hammaga ko'rinadi, xatolar shaxsiy. Eslatma uchun bot yozish ruxsatini so'raydi. Sessiya `attempts` ni qayta ishlatadi.
- **To'lov:** Telegram Mini App'da raqamli xizmat uchun Stars talab qilinishi va Click/Payme/Uzum ziddiyati 4-bosqich boshida hal qilinadi. Bepul muddat `users.created_at` dan hisoblanadi.

## 13. Quruvchiga qoldirilgan

Komponentlarga bo'lish, vizual uslub (Telegram mavzu ranglari asosida), indekslar, sahifalash o'lchami, kod uzunligi.
