# Student Quiz 1-bosqich (Asos) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Telegram Mini App'da test tuzish, ulashish va yechishning to'liq ishlaydigan birinchi versiyasi.

**Architecture:** Backend (`student_quiz`, "B:") FastAPI shabloni tartibida kengayadi: `router → service → repository`. Frontend (`student-quiz-frontend`, "F:") React SPA, bitta domendan `/api` orqali gaplashadi. Urinish boshlanganda savollar nusxasi olinadi, shuning uchun natijalar testning keyingi tahriridan mustaqil.

**Tech Stack:** Python 3.13, FastAPI, SQLAlchemy 2, PostgreSQL 17, Redis; React 19, TypeScript, Vite, React Router, TanStack Query, i18next, MathLive, Vitest.

**Spec:** `docs/superpowers/specs/2026-12-11-student-quiz-asos-design.md`

## Global Constraints

- Muallifga kim yechgani, bahosi yoki xatolari hech qaysi API orqali berilmaydi.
- `is_correct` urinish yakunlanmaguncha muallifdan boshqaga yuborilmaydi.
- Tillar `uz` (lotin), `ru`, `en`; mavzular `system`, `light`, `dark`. UI matni faqat tarjima fayllarida.
- Test: 1–200 savol; savolda 2–10 variant, kamida 1 to'g'ri; har variantda matn yoki rasm.
- Baho: 86–100 → 5, 71–85 → 4, 56–70 → 3, 0–55 → 2. Foiz yarimdan yuqoriga yaxlitlanadi.
- Formula: matnda `$...$`, haqiqiy dollar `\$`. `\href`, `\url`, `\html*` rad etiladi.
- `commit` faqat service'da; relationship `lazy="raise"`; xatolar `AppError` vorisi.
- Tekshiruv: B: `make test && make lint`; F: `make test && make lint && make build`. Commit ikkala repoda task oxirida.

## Review Focus

1. "Boshlash" yoki "Yakunlash" ikki marta bosilsa: bitta urinish, bir xil natija (Task 6).
2. Internet uzilib javob saqlanmasa: jimgina yo'qolmaydi, belgi turadi va qayta yuboriladi (Task 9).
3. Matnda juftsiz `$` ("narxi 5$"): matn yo'qolmaydi, oddiy dollar bo'lib chiqadi (Task 1).
4. Havola qoralama, o'chirilgan yoki yashirilgan testga olib borsa: tushunarli "test topilmadi" sahifasi (Task 5, 9).
5. Ilova Telegramdan tashqarida ochilsa: oq ekran emas, "Telegramda oching" yozuvi (Task 3).

## Fayllar

```
B: src/apps/auth/       telegram_auth.py (imzo), referral.py; mavjud fayllar kengayadi
   src/apps/quiz/       models, schemas, repository, service, public_router, author_router, rules.py
   src/apps/attempt/    models, schemas, repository, service, router, scoring.py
   src/apps/content/    models, schemas, repository, service, router
   src/make_admin.py
F: src/api/             client.ts (token, xato), har bo'lim uchun so'rovlar
   src/rich-text/       parse.ts, RichText.tsx, FormulaEditor.tsx, keyboards.ts
   src/telegram/        telegram.ts (WebApp o'rami), startParam.ts
   src/i18n/            uz.json, ru.json, en.json
   src/pages/           har ekran alohida fayl
```

---

### Task 1: Formula editori (eng katta xavf, birinchi)

**Files:** F: Create `src/rich-text/{parse.ts,parse.test.ts,RichText.tsx,FormulaEditor.tsx,keyboards.ts}`, `src/pages/FormulaDemo.tsx`; Modify `src/App.tsx`, `package.json`, `Makefile`

**Interfaces — Produces:**
- `type Part = { type: 'text' | 'formula'; value: string }`, `parse(source: string): Part[]`, `serialize(parts: Part[]): string`
- `<RichText source={string} />`, `<RichTextInput value={string} onChange={(v: string) => void} />`
- `<FormulaEditor initial={string} onDone={(latex: string) => void} onCancel={() => void} />`

- [ ] **Step 1:** `vitest`, `jsdom`, `@testing-library/react`, `mathlive` ni o'rnating; `npm test` = `vitest run`; Makefile'ga `test`.
- [ ] **Step 2: Yiqiladigan testlar**

```ts
const t = (value: string) => ({ type: 'text', value })
const f = (value: string) => ({ type: 'formula', value })
test.each([
  ['salom', [t('salom')]],
  ['a $x^2$ b', [t('a '), f('x^2'), t(' b')]],
  ['narxi 5$', [t('narxi 5$')]],
  ['5\\$ va $x$', [t('5$ va '), f('x')]],
  ['$$', [t('$$')]],
  ['', []],
])('parse %s', (source, parts) => expect(parse(source)).toEqual(parts))
test('serialize escapes dollars', () =>
  expect(parse(serialize([t('5$ $'), f('x')]))).toEqual([t('5$ $'), f('x')]))
```

- [ ] **Step 3:** `parse` va `serialize` ni yozing; testlar o'tsin.
- [ ] **Step 4:** `RichText`: matn React tuguni, formula MathLive `convertLatexToMarkup`; uzun formula `overflow-x: auto`. Test: `<img onerror>` matni DOM'da element yaratmaydi.
- [ ] **Step 5:** `FormulaEditor`: `<math-field>`, `mathVirtualKeyboardPolicy="manual"`, klaviatura tablari Algebra, Analiz, Geometriya, Kimyo, LaTeX. `validateLatex` xato qaytarsa "Tayyor" o'chiq.
- [ ] **Step 6:** `RichTextInput`: `ƒx` tugmasi; mavjud formula bosilsa uning LaTeX'i bilan ochiladi.
- [ ] **Step 7:** `FormulaDemo` da spec 6-bo'limidagi 10 ta qabul namunasi va bo'sh editor.
- [ ] **Step 8: TO'XTASH NUQTASI.** Demo HTTPS tunnel orqali Telegramda Android va iPhone'da ochiladi; buyurtmachi 10 namunani yozib ko'radi. Ishlamasa, davom etmasdan muqobil editor muhokama qilinadi.
- [ ] **Step 9:** Commit `feat: add formula editor`.

### Task 2: Telegram login va referal

**Files:** B: Create `src/apps/auth/{telegram_auth,referral}.py`, `src/make_admin.py`, migratsiya, `tests/test_telegram_auth.py`; Modify `src/apps/auth/{models,schemas,auth_service,auth_router,user_router,user_service,dependencies}.py`, `src/common/rate_limit.py`, `src/core/config.py`, `src/apps/file/router.py`, `Makefile`

**Interfaces — Produces:**
- `verify_init_data(init_data: str, bot_token: str, now: datetime) -> InitData`; `InitData(telegram_id: int, full_name: str, username: str | None, language_code: str | None, start_param: str | None)`; xato: `InvalidInitDataError` (401, `invalid_init_data`)
- `parse_start_param(value: str | None) -> StartParam(quiz_code: str | None, referral_code: str | None)`
- `AuthService.login_with_telegram(init_data: str) -> TokenPair`
- `POST /auth/telegram {init_data}`; `GET /users/me → MeOut` = `UserOut` + `username, language, theme, referral_link, referral_count`
- `UserRateLimit(times, seconds)` (`apps/auth/dependencies.py`)
- `tests/conftest.py`: `sign_init_data(user: dict, start_param=None, auth_date=None) -> str`

Qarorlar: `users` ga `telegram_id` BigInteger unique null, `username`, `language` (standart `uz`), `theme` (`system`), `referral_code` String(8) unique, `referred_by_id` FK SET NULL; `email` null bo'lishi mumkin. Migratsiya eski userlarga referal kod beradi. Formatlar: `r_([A-Za-z0-9]{8})`, `t_([A-Za-z0-9]{10})(_([A-Za-z0-9]{8}))?`; noto'g'risi jim e'tiborsiz. Sozlama: `TELEGRAM_BOT_USERNAME`. Referalning "kodsiz havola → muallif" qoidasi Task 4'da ulanadi.

- [ ] **Step 1: Yiqiladigan testlar**
  - `test_new_user_signs_in`: 200; `is_verified is True`, `email is None`, `language == "ru"` (`language_code="ru-RU"`); `"fr"` → `"uz"`.
  - `test_second_login_same_user`: user soni 1, `full_name` yangilanadi, `language` yangilanmaydi.
  - `test_bad_init_data` (parametrize: boshqa token imzosi, o'zgartirilgan user, hash yo'q, 1 soatu 1 soniya eski, bo'sh): 401 `invalid_init_data`.
  - `test_concurrent_first_login`: `asyncio.gather` 2 ta → ikkalasi 200, user soni 1.
  - `test_referral`: yangi user `r_<kod>` → `referral_count == 1`; mavjud user, o'z kodi, noma'lum kod → o'zgarmaydi.
  - `test_telegram_user_survives_cleanup`: 8 kunlik user `delete_unverified_users` dan keyin qoladi.
  - `test_user_rate_limit`: bitta IP'dan ikki user bir-birining limitini yemaydi.
  - `test_update_language_theme`: PATCH saqlaydi; `language="xx"` → 422.
- [ ] **Step 2:** `make test` → yangi testlar yiqiladi.
- [ ] **Step 3:** Imzo: `hash` dan tashqari maydonlar `k=v` saralanib `\n` bilan; kalit `HMAC_SHA256("WebAppData", token)`; `compare_digest`. Bot tokeni bo'sh bo'lsa rad etiladi.
- [ ] **Step 4:** Model, migratsiya, login. Parallel kirish: `IntegrityError` → rollback va qayta o'qish.
- [ ] **Step 5:** `RateLimit` tekshiruvini `check(path, who)` ga ajrating; `UserRateLimit` user id bilan chaqiradi; fayl yuklash unga o'tadi.
- [ ] **Step 6:** `make admin tg=<id>`: user topilmasa "avval botga kiring".
- [ ] **Step 7:** `make test && make lint`; commit `feat: sign in with Telegram and referrals`.

### Task 3: Frontend karkasi

**Files:** F: Create `src/api/client.ts`, `src/telegram/{telegram,startParam}.ts`, `src/i18n/*`, `src/theme.ts`, `src/pages/{Layout,OpenInTelegram}.tsx`, testlar; Modify `src/App.tsx`, `vite.config.ts`

**Interfaces — Consumes:** Task 2 API. **Produces:** `api<T>(method, path, body?): Promise<T>` (xato: `ApiError{status, code}`), `useMe()`, `startRoute(param?: string): string`, `errorText(error: unknown): string`

- [ ] **Step 1: Yiqiladigan testlar**
  - `startRoute('t_abcdefghij_12345678') === '/q/abcdefghij'`; `startRoute('r_12345678') === '/'`; `startRoute('xx') === '/'`.
  - `api`: 401 → refresh bir marta → so'rov takrorlanadi; parallel ikki 401 → bitta refresh; refresh yiqilsa `initData` bilan qayta login.
  - `initData` bo'sh → "Telegramda oching" sahifasi.
  - uz, ru, en kalitlari to'plami bir xil.
- [ ] **Step 2:** Yiqilishini ko'ring, yozing, o'tkazing. Tokenlar faqat xotirada. Mavzu `data-theme` va Telegram CSS o'zgaruvchilari; `system` Telegram `colorScheme` iga ergashadi va `themeChanged` ni eshitadi.
- [ ] **Step 3:** Pastki menyu Global, Testlarim, Tarix, Profil; Telegram BackButton. Dev uchun tunnel manzili `ALLOWED_HOST` env'dan.
- [ ] **Step 4:** Commit `feat: add app shell`.

### Task 4: Test tuzish API

**Files:** B: Create `src/apps/quiz/*`, migratsiya, `tests/test_quiz.py`; Modify `src/models.py`, `src/api.py`, `src/apps/auth/referral.py`

**Interfaces — Produces:**
- Modellar spec 5-bo'limidagidek: `Quiz`, `Question`, `Option`; `Quiz.code` 10 belgi [A-Za-z0-9].
- `question_problems(question) -> list[str]`, `publish_problems(quiz) -> list[str]` (`rules.py`); xato `QuizNotReadyError` (409, `quiz_not_ready`).
- `check_rich_text(value: str) -> str` (taqiqlangan buyruqlar → 422; 5000 belgigacha).
- `QuestionIn{text, image_id?, options: [{text, image_id?, is_correct}]}` (0–10 variant); `QuizOut{..., share_url}`.
- API: spec 10-bo'limidagi muallif yo'llari. `share_url = t.me/<bot>?startapp=t_<code>_<so'rovchining referal kodi>`.

Qarorlar: `author_id` FK SET NULL; `image_id` faqat userning o'z yuklagan fayli bo'lishi mumkin; `PUT /questions/{id}` variantlarni to'liq almashtiradi.

- [ ] **Step 1: Yiqiladigan testlar**
  - `test_create_and_publish`: to'liq oqim, `status == "published"`.
  - `test_publish_requirements` (parametrize: savolsiz, 1 variant, to'g'ri javobsiz, bo'sh variant) → 409 `quiz_not_ready`; faqat rasmli variant → 200.
  - `test_published_stays_valid`: oxirgi savolni o'chirish yoki to'g'ri javobni olib tashlash → 409.
  - `test_limits`: 201-savol → 409; 11 variant → 422.
  - `test_draft_allows_unmarked_answers`: `is_correct` siz saqlanadi.
  - `test_only_author`: begona GET/PATCH/DELETE → 404.
  - `test_foreign_image` → 404. `test_forbidden_latex`: `$\href{javascript:1}{x}$` → 422.
  - `test_reorder`: id'lar to'plami mos kelmasa 422.
  - `test_referral_falls_back_to_author`: `t_<code>` bilan kirgan yangi user muallifga yoziladi.
- [ ] **Step 2:** Yiqilishini ko'ring; model va migratsiya; service; `make test && make lint`.
- [ ] **Step 3:** Commit `feat: add quiz authoring API`.

### Task 5: Global ro'yxat va test sahifasi API

**Files:** B: Create `src/apps/quiz/public_router.py`; Modify `quiz/{repository,service,schemas}.py`; Test `tests/test_quiz_public.py`

**Interfaces — Produces:** `GET /quizzes?search&category_id&page → Page[QuizCard]`; `GET /quizzes/by-code/{code} → QuizCard{id, code, title, description, category, question_count, rating_avg, rating_count, share_url, author_name, is_mine}`; `QuizRepository.get_available(code) -> Quiz | None`

- [ ] **Step 1: Yiqiladigan testlar:** `link` testi ro'yxatda yo'q, kod bilan ochiladi; qoralama, o'chirilgan, yashirilgan → 404; qidiruv va fan filtri; javobda `is_correct` va savol matni yo'q; ro'yxat so'rovlari soni 1 va 20 ta testda teng.
- [ ] **Step 2:** Yozing (title uchun trigram indeks, `category` dagidek); tekshiring; commit `feat: add public quiz list`.

### Task 6: Yechish, natija, rate API

**Files:** B: Create `src/apps/attempt/*`, migratsiya, `tests/test_attempt.py`, `tests/test_scoring.py`; Modify `src/models.py`, `src/api.py`, `src/core/config.py`

**Interfaces:**
- Consumes: `QuizRepository.get_available`.
- Produces: `score(snapshot: dict, answers: dict) -> Score(correct, total, percent, grade)`; `Attempt`, `QuizRating` modellari; `AttemptOut{id, quiz_title, status, questions:[{id,text,image,multiple,options:[{id,text,image}]}], answers}`; yakunlangach qo'shimcha `correct_count, total, percent, grade, can_rate` va `options[].is_correct`.

Qarorlar: `snapshot` JSONB `{"title", "questions":[{"id","text","image","options":[{"id","text","image","is_correct"}]}]}`; `answers` JSONB `{"<question_id>": [option_id]}`. `(quiz_id, user_id) WHERE status='in_progress'` qisman unique indeks. Javob va yakunlash qatorni `FOR UPDATE` bilan oladi. Chegaralar `GRADE_LIMITS = {5: 86, 4: 71, 3: 56}`. `quiz_id` SET NULL, `user_id` CASCADE.

- [ ] **Step 1: Yiqiladigan testlar**

```python
@pytest.mark.parametrize(
    ("correct", "total", "percent", "grade"),
    [
        (25, 25, 100, 5),
        (86, 100, 86, 5),
        (85, 100, 85, 4),
        (71, 100, 71, 4),
        (70, 100, 70, 3),
        (56, 100, 56, 3),
        (55, 100, 55, 2),
        (0, 3, 0, 2),
        (2, 3, 67, 3),
        (1, 200, 1, 2),
    ],
)
def test_grade(correct, total, percent, grade): ...


@pytest.mark.parametrize(
    ("chosen", "points"),
    [
        ([1, 2], 1),
        ([2, 1], 1),
        ([1], 0),
        ([1, 2, 3], 0),
        ([], 0),
    ],
)
def test_multiple_answers(chosen, points): ...  # to'g'ri: 1 va 2
```

  - `test_answers_do_not_leak`: yakunlanmagan javob matnida `is_correct` yo'q, `multiple` bor.
  - `test_double_start`: parallel 2 ta → bir xil id. `test_double_finish`: ikkinchisi bir xil javob.
  - `test_resume`: javoblar saqlangan. `test_retry`: yakundan keyin yangi id.
  - `test_snapshot`: muallif savolni o'zgartirib testni o'chirsa ham natija o'zgarmaydi.
  - `test_foreign_attempt`: muallif ham, boshqa user ham → 404.
  - `test_bad_answer`: begona savol/variant → 422; yakunlangandan keyin → 409.
  - `test_rating`: yakunlamagan → 403, muallif → 403, 0 va 6 → 422, qayta bersa soni 1 va qiymat yangi.
- [ ] **Step 2:** Yiqilishini ko'ring; yozing; `make test && make lint`; commit `feat: add attempts and ratings`.

### Task 7: Qo'llanma, huquqiy sahifalar, admin API

**Files:** B: Create `src/apps/content/*`, migratsiya (boshlang'ich matnlar bilan), `src/apps/quiz/admin_router.py`, `tests/test_content.py`; Modify `src/api.py`, `src/models.py`

**Interfaces — Produces:** `GET /content/{kind} → [{id, title, body}]` (user tilida); `GET/POST/PATCH/DELETE /admin/content`; `PATCH /admin/quizzes/{id} {is_hidden}`. Fanlar mavjud `/category` orqali.

- [ ] **Step 1: Yiqiladigan testlar:** til bo'yicha matn; `position` tartibi; oddiy user `/admin` → 403; yashirilgan test 404 beradi; boshlang'ich ma'lumotda uchala `kind` va uch til to'la.
- [ ] **Step 2:** Yozing. Qo'llanma bo'limlari: test tuzish, formula, ulashish va referal, yechish va baho, tarix. Terms/Privacy'da `[ega nomi]`, `[aloqa]` ko'rinib turadi.
- [ ] **Step 3:** Tekshiring; commit `feat: add content pages and admin API`.

### Task 8: Test tuzish ekranlari

**Files:** F: Create `src/pages/{MyQuizzes,QuizEdit,QuestionEdit}.tsx`, `src/api/quizzes.ts`, `src/components/ImagePicker.tsx`, testlar

**Interfaces — Consumes:** Task 1 `RichTextInput`, Task 3 `api`, Task 4 API. **Produces:** `shareQuiz(url, title)` — Telegram `https://t.me/share/url` oynasi.

- [ ] **Step 1: Yiqiladigan testlar:** variant qo'shish 10 tada to'xtaydi; bir nechta to'g'ri javob belgilanadi; saqlash xatosida kiritilgan matn qoladi; `quiz_not_ready` da sabab ko'rinadi.
- [ ] **Step 2:** Yozing: ro'yxat (qoralama belgisi bilan), test sozlamasi (nom, tavsif, fan, ko'rinish), savollar tartibi, savol ekrani, chop etish, ulashish, tasdiq bilan o'chirish (Telegram `showConfirm`).
- [ ] **Step 3:** Tekshiring; commit `feat: add quiz editor`.

### Task 9: Yechish ekranlari

**Files:** F: Create `src/pages/{Global,QuizPage,Attempt,Result,History}.tsx`, `src/api/attempts.ts`, testlar

**Interfaces — Consumes:** Task 1 `RichText`, Task 5–6 API, Task 8 `shareQuiz`.

- [ ] **Step 1: Yiqiladigan testlar:** bitta javobli savolda radio, `multiple` da belgilash va "bir nechta javob" yozuvi; javob yuborilmasa "saqlanmadi" belgisi va qayta urinish, saqlanmaguncha yakunlash o'chiq; javobsiz savol bo'lsa yakunlashda nechtaligi aytiladi; 404 → "test topilmadi" sahifasi; natijada baho, `92% · 23/25`, yulduzlar (`can_rate`).
- [ ] **Step 2:** Yozing: global qidiruv va fan filtri, test sahifasi, savollar orasida yurish, natija va xatolar, tarix.
- [ ] **Step 3:** Tekshiring; commit `feat: add quiz solving`.

### Task 10: Profil va admin ekranlari

**Files:** F: Create `src/pages/{Profile,Content,Admin}.tsx`, testlar

**Interfaces — Consumes:** Task 2 `MeOut`, Task 7 API.

- [ ] **Step 1: Yiqiladigan testlar:** til almashsa matn darhol o'zgaradi va PATCH ketadi; mavzu `data-theme` ni o'zgartiradi; Markdown ichidagi HTML element bo'lib chiqmaydi; admin bo'limi faqat `is_superuser` da.
- [ ] **Step 2:** Yozing, tekshiring; commit `feat: add profile and admin`.

### Task 11: Production va yakuniy sinov

**Files:** F: Create `Dockerfile`, `nginx.conf`, `.github/workflows/ci.yml`; Delete `src/pages/FormulaDemo.tsx`. B: Modify `docker/compose.prod.yml`, `docker/nginx/nginx.conf`, `.envs/.env.example`, `README.md`

Qarorlar: frontend o'z nginx imageni yig'adi (SPA fallback); backend prod compose'iga `frontend` servisi (`FRONTEND_DIR`, standart `../../student-quiz-frontend`) qo'shiladi. Backend nginx: `/api/`, `/health/` → api; `/media/` → fayl; qolgani → frontend. `APP_NAME="Student Quiz"`.

- [ ] **Step 1:** Yozing. `make prod-up` → `/` HTML, `/q/abc` HTML, `/api/v1/content/guide` JSON 401, `/health/live` 200.
- [ ] **Step 2:** CI yashil (ikkala repo).
- [ ] **Step 3: Qo'lda, Android va iPhone Telegramida:** test tuzish (formula, rasm, ikki to'g'ri javob) → ulash → yangi akkaunt havoladan kiradi → yechadi → baho → rate → tarix; taklif qilganlar soni 1; uch til; uch mavzu; ilovani o'rtada yopib davom ettirish.
- [ ] **Step 4:** Commit `feat: production setup`.
