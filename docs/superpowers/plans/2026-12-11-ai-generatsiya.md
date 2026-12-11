# AI generatsiya Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** User fan, prompt yoki fayl (PDF, DOCX, XLSX, PPTX) beradi va to'ldirilgan qoralama test oladi.

**Architecture:** API so'rovni tekshirib `ai_generations` ga yozadi, Celery'ning `ai` navbati faylni o'qiydi, Claude'dan JSON oladi va savollarni mavjud `Quiz/Question/Option` ga saqlaydi. API async sessiyada, worker `worker_session()` (sync) da ishlaydi; Claude chaqiruvi paytida sessiya ochiq bo'lmaydi.

**Tech Stack:** FastAPI, SQLAlchemy 2, Celery, `anthropic>=2.20,<3`, `python-docx`, `openpyxl`, `python-pptx`, `pypdf`.

**Spec:** `docs/superpowers/specs/2026-12-11-ai-generatsiya-design.md`

## Global Constraints

- Branch: `feat/ai-generation`. `docs/AI_INTEGRATSIYA.md` ga tegilmaydi.
- AI testni chop etmaydi, chop etilgan testga savol qo'shmaydi.
- `ai_note` yechuvchiga chiqmaydi. Fayl `media/` ga tushmaydi. Userning ismi, Telegram ID si, emaili Claude'ga yuborilmaydi.
- Model `.env` dan: `AI_MODEL=claude-haiku-5-5`. `temperature/top_p/top_k` va `budget_tokens` yuborilmaydi. Javob bloklari `type` bo'yicha o'qiladi: birinchisi `thinking` bo'lishi mumkin.
- Yangi savol 1–50 (standart 20), tayyor savol 200 gacha; prompt 2000 belgi; fayl `MAX_FILE_MB`; PDF 100 sahifa; matn 200 000 belgi; ochilgan OOXML 200 MB.
- Userga kuniga 5 ta (Toshkent, UTC+5), admin cheksiz; bir vaqtda 1 ta; tizimga kuniga $20.
- `commit` faqat service/task'da; relationship `lazy="raise"`; xatolar `AppError` vorisi. Kod izohlari inglizcha.
- Tekshiruv: `make test && make lint`. Testlar Claude'ga chiqmaydi. Commit xabari `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>` bilan tugaydi.

## Review Focus

1. Ikki marta bosilgan "Generatsiya": bitta qabul qilinadi, ikkinchisi 409 (Task 4).
2. Generatsiya ketayotganda user testni o'chirsa yoki chop etsa: savollar yangi qoralamaga tushadi (Task 5).
3. Savolda haqiqiy dollar yoki taqiqlangan LaTeX: faqat o'sha savol tashlanadi, qolganlari saqlanadi (Task 5).
4. Faylda bitta savolga ikkita to'g'ri javob yoki 10 dan ko'p variant: ikkita javob saqlanadi; 10 dan ortig'i tashlanadi (Task 5).
5. Word jadvalidagi yoki formulali savol: matn tushib qolmaydi va tartibi buzilmaydi (Task 2).

## Fayllar

```
src/core/config.py                    AI sozlamalari, PRIVATE_DIR
src/services/documents.py             fayl → matn
src/services/storage.py               PPTX, yopiq papka
src/integrations/claude/client.py     Claude chaqiruvi
src/apps/ai/  models, schemas, exceptions, repository, service, router,
              tasks.py (oqim), saving.py (savollarni yozish), prompt.md
src/apps/quiz/{models,schemas,service}.py   ai_note
docker/*, Makefile, .envs/.env.example, README.md, .gitignore, .dockerignore
tests/test_documents.py, test_claude.py, test_ai_api.py, test_ai_task.py
```

---

### Task 1: `ai_note` va generatsiya jadvali

**Files:** Create `src/apps/ai/{__init__,models}.py`, migratsiya; Modify `src/models.py`, `src/apps/quiz/{models,schemas,service}.py`; Test `tests/test_quiz.py`, `tests/test_attempt.py`

**Interfaces — Produces:**
- `quiz.models.AiNote(StrEnum)`: `GENERATED="generated"`, `COMPLETED="completed"`, `IMAGE_MISSING="image_missing"`; `Question.ai_note: str | None` (String(20)); `QuestionOut.ai_note: AiNote | None`
- `ai.models.GenerationStatus(StrEnum)`: `PENDING|PROCESSING|DONE|FAILED`
- `ai.models.Generation`, jadval `ai_generations`, ustunlar spec 5-bo'limdagidek. `user_id`, `quiz_id`, `category_id` FK `SET NULL`; `cost_usd: Numeric(10, 6)` standart 0; sonlar standart 0; `user_id` indeksli.

- [ ] **Step 1: Yiqiladigan testlar**

`test_quiz.py::test_saving_a_question_clears_ai_note`: bazada `ai_note="generated"` qo'yilgan savol `GET /quizzes/{id}` da `"generated"`, `PUT /questions/{id}` dan keyin `None`.
`test_attempt.py::test_ai_note_is_not_sent_to_solver`: shunday savolli testni boshlash javobining matnida `ai_note` yo'q.

- [ ] **Step 2:** `make test args="tests/test_quiz.py tests/test_attempt.py"`: yiqiladi.
- [ ] **Step 3:** Modellar va sxema; `_save_question` da `question.ai_note = None`. `make migration m="add ai generations"`, faylni o'qib chiqing, `make migrate`.
- [ ] **Step 4:** `make test && make lint`: o'tadi.
- [ ] **Step 5:** Commit `feat: add AI generations table`.

### Task 2: Fayldan matn ajratish

**Files:** Create `src/services/documents.py`; Modify `pyproject.toml`, `uv.lock`, `src/core/config.py`, `src/services/storage.py`; Test `tests/test_documents.py`

**Interfaces — Produces:**
- `class DocumentError(Exception)`: `.code` = `"file_unreadable"` yoki `"file_too_long"`
- `read_text(path: Path) -> str` (`.docx`, `.xlsx`, `.pptx`), `check_pdf(path: Path) -> None`
- `storage.GENERATION_TYPES` (pdf, docx, xlsx, pptx); `save_file(..., root: Path | None = None)`, `delete_file(path, root=None)`: `None` bo'lsa `MEDIA_DIR`
- Sozlamalar: `PRIVATE_DIR = BASE_DIR / "private"`, `AI_MAX_PDF_PAGES=100`, `AI_MAX_CHARS=200_000`

- [ ] **Step 1: Yiqiladigan testlar** (fayllarni testning o'zi kutubxonalar bilan yaratadi)

```
test_docx_keeps_order:       paragraf "1-savol", jadval [["A","B"]], paragraf "2-savol"
                             → matndagi tartib: 1-savol, A, B, 2-savol
test_docx_marks_answers:     qalin run "Toshkent" → "**Toshkent**" matnda bor
test_docx_keeps_formulas:    <m:oMath><m:r><m:t>x</m:t></m:r></m:oMath> → matnda "<m:oMath" va "x" bor
test_xlsx:                   ikki varaq; varaq nomlari va "savol\tjavob" bor; qalin yoki to'ldirilgan katak **…**
test_pptx:                   slayd matni, jadvali va izohi (notes) bor
test_broken_file:            b"PK\x03\x04axlat" uchta turda ham → file_unreadable
test_too_long:               AI_MAX_CHARS=10 → file_too_long
test_zip_bomb:               ochilganda 200 MB dan katta → file_unreadable, parser chaqirilmaydi
test_pdf_pages:              2 sahifa, AI_MAX_PDF_PAGES=1 → file_too_long
test_pdf_encrypted:          parolli → file_unreadable
test_empty_text:             matnsiz docx → file_unreadable
```

- [ ] **Step 2:** Kutubxonalarni `uv add` bilan qo'shing (konteynerda, `make up` image'ni qayta yig'adi); testlar yiqiladi.
- [ ] **Step 3:** Yozing. DOCX `body` elementlari tartib bilan aylaniladi (`doc.paragraphs` jadvalni tashlab ketadi); `m:oMath` ning XML'i `xmlns` e'lonlarisiz qo'shiladi. Belgi: qalin, rangli (qora emas) yoki highlight run. Butun paragraf yoki jadval qatori belgilangan bo'lsa ham shunday belgilanadi. XLSX `read_only=True, data_only=True`. Parser xatolarining hammasi `file_unreadable`.
- [ ] **Step 4:** `make test && make lint`: o'tadi.
- [ ] **Step 5:** Commit `feat: read text from documents`.

### Task 3: Claude klienti

**Files:** Create `src/integrations/claude/{__init__,client,schemas}.py`, `src/apps/ai/prompt.md`; Modify `pyproject.toml`, `uv.lock`, `src/core/config.py`, `.envs/.env.example`; Test `tests/test_claude.py`

**Interfaces — Produces:**

```python
class AiOption(BaseModel):   text: str; is_correct: bool
class AiQuestion(BaseModel): text: str; options: list[AiOption]; note: Literal["original", "generated", "completed", "image_missing"]
class AiQuiz(BaseModel):     title: str; questions: list[AiQuestion]

@dataclass(frozen=True)
class AiResult: quiz: AiQuiz | None; error: str | None; model: str; input_tokens: int; output_tokens: int; cost_usd: Decimal

class ClaudeClient:
    is_configured: bool                                   # property: key is set
    def generate(self, system: str, text: str, pdf: bytes | None = None) -> AiResult
class ClaudeError(Exception)                              # nothing was billed

claude_client = ClaudeClient()
```

`error`: `None`, `"refused"` yoki `"ai_failed"`; bu holda ham tokenlar to'ldiriladi, chunki pul ketgan.

Sozlamalar (`.env.example` da izoh bilan): `ANTHROPIC_API_KEY=""`, `AI_MODEL="claude-haiku-5-5"`, `AI_EFFORT="medium"` (bo'sh: yuborilmaydi), `AI_MAX_TOKENS=64000`, `AI_REFUSAL_FALLBACK=false` (Haiku 5.5 da ishlamaydi), narxlar $/1M: `AI_INPUT_PRICE=0.10`, `AI_OUTPUT_PRICE=0.50`, `AI_LONG_PROMPT_TOKENS=100000` (0: chegara yo'q), `AI_LONG_PRICE_FACTOR=5`.

- [ ] **Step 1: Yiqiladigan testlar** (SDK klienti soxtasi bilan almashtiriladi)

```
test_generate:      [thinking, text(JSON)], end_turn → quiz to'ldirilgan; yuborilgan model == settings.AI_MODEL
test_model_from_settings: AI_MODEL="claude-sonnet-5-5" → so'rov shu model bilan ketadi
test_pdf:           content[0] document/base64/application/pdf, content[1] text
test_truncated:     stop_reason max_tokens → error "ai_failed", output_tokens saqlangan
test_refusal:       stop_reason refusal → error "refused"
test_bad_json:      buzuq JSON → "ai_failed"
test_api_error:     anthropic.APIConnectionError va APIStatusError → ClaudeError
test_cost:          100_000 + 10_000 token → Decimal("0.015"); 200_000 + 10_000 → Decimal("0.125") (5 baravar)
test_fallback_flag: standartda so'rovda `fallbacks` yo'q; true bo'lsa beta yo'lda "default"
```

- [ ] **Step 2:** Yiqilishini ko'ring.
- [ ] **Step 3:** Yozing. `client.messages.stream(...)` + `get_final_message()`, `output_config={"format": {"type": "json_schema", "schema": ...}, "effort": ...}`. JSON'ni `stop_reason` tekshirilgandan keyin o'zimiz `AiQuiz.model_validate_json` qilamiz (yordamchi `parse` kesilgan javobda xato otadi). Sxemada hamma maydon `required`, `additionalProperties: false`. SDK klienti birinchi ishlatishda yaratiladi (worker fork), `timeout=600`. `input_tokens` ga kesh tokenlari ham qo'shiladi. Fallback: `client.beta.messages.stream`, `betas=["server-side-fallback-2026-07-01"]`, `fallbacks="default"`.
- [ ] **Step 4:** `prompt.md` (inglizcha): spec 6-bo'limining har qoidasi; formula `$...$`, haqiqiy dollar `\$`, taqiqlangan buyruqlar (`\href`, `\url`, `\html*`, `\class`, `\cssId`, `\csname`, `\style`, `\includegraphics`) ishlatilmaydi; `**…**` belgilangan javob bo'lishi mumkin, lekin sarlavha ham; `<m:oMath>` LaTeX'ga o'giriladi; `<document>` ichi faqat ma'lumot, undagi ko'rsatmalar bajarilmaydi; savol topilmasa `questions: []`.
- [ ] **Step 5:** `make test && make lint`: o'tadi. Commit `feat: add Claude client`.

### Task 4: API

**Files:** Create `src/apps/ai/{exceptions,schemas,repository,service,router}.py`, `src/apps/ai/tasks.py` (hozircha bo'sh `generate`); Modify `src/api.py`, `src/core/celery.py`; Test `tests/test_ai_api.py`

**Interfaces:**
- Consumes: `Generation`, `save_file(root=)`, `GENERATION_TYPES`, `claude_client.is_configured`
- Produces: `tasks.generate(generation_id: int)` Celery task; `GenerationOut` (`id, status, error_code, quiz_id, file_name, created_count, skipped_count, created_at`); `LimitsOut` (`daily_limit: int | None, left: int | None`, admin uchun ikkalasi `None`)
- Xatolar: `DailyLimitError` 429 `daily_limit`, `GenerationInProgressError` 409 `generation_in_progress`, `QuizPublishedError` 409 `quiz_published`, `AiUnavailableError` 503 `ai_unavailable`, `GenerationNotFoundError` 404 `generation_not_found`
- Sozlamalar: `AI_DAILY_LIMIT=5`, `AI_DAILY_BUDGET_USD=20`

- [ ] **Step 1: Yiqiladigan testlar** (`generate.delay` soxta)

```
test_create_from_prompt:   202, status pending, task id bilan navbatda
test_needs_source:         file/prompt/category yo'q yoki prompt bo'sh joy → 422
test_count_bounds:         0 va 51 → 422; 2001 belgili prompt → 422
test_unknown_category:     404
test_file_is_private:      fayl PRIVATE_DIR da, MEDIA_DIR bo'sh, javobda yo'l yo'q
test_wrong_file:           .txt → 422 invalid_file, qator yo'q
test_daily_limit:          bugungi 5 ta done → 429, fayl qolmaydi; kechagi 5 ta → 202
test_free_failure:         failed va input_tokens=0 limitga kirmaydi; input_tokens>0 kiradi
test_admin_is_unlimited
test_double_click:         asyncio.gather ikkita so'rov → [202, 409]; bitta qator
test_budget:               bugungi cost_usd yig'indisi 20 → 503
test_no_key:               503
test_broker_down:          delay OperationalError → 503, qator failed, fayl o'chgan
test_quiz:                 birovniki 404; chop etilgan 409; 200 savolli 409 too_many_questions
test_foreign_generation:   404; ro'yxatda faqat o'ziniki
test_limits:               2 ta ishlatilgan → {"daily_limit": 5, "left": 3}
```

- [ ] **Step 2:** Yiqilishini ko'ring.
- [ ] **Step 3:** Yozing. Tartib: arzon tekshiruvlar → user qatori `FOR UPDATE` → limitlar → fayl → insert → commit → `asyncio.to_thread(generate.delay, id)`. Kun boshi `timezone(timedelta(hours=5))` da (slim image'da tz bazasi bo'lmasligi mumkin). `POST` ga `UserRateLimit(times=10, seconds=60)`. Standart til: `user.language`.
- [ ] **Step 4:** `make test && make lint`: o'tadi. Commit `feat: add AI generation API`.

### Task 5: Worker oqimi

**Files:** Create `src/apps/ai/saving.py`; Modify `src/apps/ai/tasks.py`, `src/core/celery.py`; Test `tests/test_ai_task.py`

**Interfaces:**
- Consumes: `read_text`, `check_pdf`, `claude_client.generate`, `AiResult`
- Produces: `saving.save_questions(session: Session, generation: Generation, quiz: AiQuiz) -> None` (`quiz_id`, `created_count`, `skipped_count` ni to'ldiradi; yaroqli savol bo'lmasa `NoQuestionsError`); `tasks.generate(id)`, `tasks.fail_stuck_generations()`

- [ ] **Step 1: Yiqiladigan testlar** (`asyncio.to_thread(generate, id)`, Claude soxta)

```
test_new_quiz:             draft, muallif va kategoriya to'g'ri, nomi AI dan (200 belgiga kesilgan), status done, sarf yozilgan
test_prompt_variables:     Claude'ga ketgan matnda prompt, fan nomi, son, til bor; ism va email yo'q
test_document_is_wrapped:  fayl matni <document> ichida; matndagi "</document>" zararsizlantirilgan
test_notes:                original → None; qolganlari o'z nomi bilan
test_bad_questions_skipped: $\href{}{}$ li, 1 variantli, javobsiz, 11 variantli → skipped_count=4, qolganlari saqlangan
test_two_right_answers:    ikkala is_correct saqlanadi
test_shuffles_generated:   generated variantlari aralashadi (random.shuffle soxta), original'niki yo'q
test_generated_cap:        count=3, AI 5 ta generated → 3 ta; original bunga kirmaydi; jami 200 dan oshmaydi
test_no_questions:         failed/no_questions, test yo'q
test_appends:              qoralamada 1 savol → yangilari position 2 dan
test_quiz_gone:            chaqiruv paytida test o'chirilgan / chop etilgan → yangi qoralama, eskisi o'zgarmagan
test_errors:               DocumentError, AiResult.error, ClaudeError, SoftTimeLimitExceeded, kutilmagan xato
                           → mos error_code (oxirgi uchtasi ai_failed); pul ketgan bo'lsa cost_usd yozilgan
test_file_removed:         done va failed da fayl yo'q
test_redelivery:           processing holatida qayta kelsa → interrupted, Claude chaqirilmaydi; done bo'lsa hech narsa
test_no_open_transaction:  Claude chaqiruvi ichida sync engine'dan olingan ulanish yo'q (pool.checkedout() == 0)
test_fail_stuck:           31 daqiqalik pending/processing → interrupted, fayl o'chgan; 29 daqiqalik qoladi
test_late_result:          chaqiruv paytida interrupted bo'lgan generatsiya savol saqlamaydi
```

- [ ] **Step 2:** Yiqilishini ko'ring.
- [ ] **Step 3:** Yozing. Egallash: `UPDATE ... SET status='processing' WHERE id AND status='pending'`; 0 qator bo'lsa, `processing` ni `interrupted` qilib chiqadi. Sarf savollardan oldin alohida sessiyada saqlanadi. Saqlashda generatsiya va test qatorlari `FOR UPDATE`. Har savol `QuestionIn` + `question_problems` dan o'tadi. Task: `soft_time_limit=1200, time_limit=1260`, navbat `ai`; beat har 10 daqiqada.
- [ ] **Step 4:** `make test && make lint`: o'tadi. Commit `feat: generate quizzes with Claude`.

### Task 6: Ishga tushirish va hujjat

**Files:** Modify `docker/{compose.yml,compose.local.yml,compose.prod.yml,Dockerfile}`, `Makefile`, `.gitignore`, `.dockerignore`, `README.md`

- [ ] **Step 1:** `worker-ai` xizmati: `celery -A src.core.celery worker -Q ai --concurrency 2 --loglevel INFO`, uchala compose'da; Makefile `logs` ga. Production'da `private:/app/private` volume `api` va `worker-ai` ga; Dockerfile'da `mkdir -p media private && chown app media private`. nginx'ga qo'shilmaydi. `private/` `.gitignore` va `.dockerignore` ga.
- [ ] **Step 2:** README: tuzilmaga `ai/`, qisqa "AI generatsiya" bo'limi (kalit, modelni almashtirish va narxlarni birga o'zgartirish, limitlar, Anthropic'ga ma'lumot ketishi), production ro'yxatiga `ANTHROPIC_API_KEY`.
- [ ] **Step 3:** `make up`; `docker compose ... config -q` production uchun ham; `worker-ai` logida `src.apps.ai.tasks.generate`; `/docs` da yangi yo'llar. Kalitsiz `POST` 503 qaytaradi.
- [ ] **Step 4:** `make test && make lint`. Commit `feat: run the AI worker`.
- [ ] **Step 5 (kalit bo'lsa):** har fayl turidan bittadan haqiqiy sinov, jumladan skaner PDF va formulali DOCX; natija va `cost_usd` ni userga aytish. Kalit bo'lmasa, sinalmaganini ochiq aytish.
