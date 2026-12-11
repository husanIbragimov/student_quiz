# AI integratsiyasi va generatsiya qilingan ma'lumotni bazaga yozish

Holat: 2026-12-11, kod o'qib yozilgan. Production sozlamalari tekshirilmagan.

Matn va qarorlar uchun faqat **Claude (Anthropic API)** ishlatiladi. Claude bazaga o'zi yozmaydi: Pydantic sxemaga
mos JSON qaytaradi, backend uni tekshiradi va SQLAlchemy orqali saqlaydi. Istisno: ovozni matnga ElevenLabs
aylantiradi (`packages/speechkit`).

## 1. AI qanday ulangan

| Qatlam | Fayl | Vazifasi |
|---|---|---|
| Klient | `packages/llmkit/src/llmkit/client.py` | `anthropic` SDK ustidagi o'ram: javob shakli, token va narx hisobi |
| Sozlama | `app/common/llm.py` | `claude()` kalit, model, narx va keshni tanlaydi |
| Promptlar | `core/agent/prompts/<nom>/vN.md` | Versiyali fayllar; versiya berilmasa eng kattasi olinadi |
| Javob shakli | asosan `core/agent/schemas.py` | Pydantic sxemalar |
| Sarf jurnali | `app/modules/audit/services/records.py` | Har chaqiruvni `llm_calls` jadvaliga yozadi |

### Chaqirish usullari

| Usul | Qaytaradi | Qayerda |
|---|---|---|
| `structured()` | Sxemaga mos JSON | Bazaga yoziladigan ma'lumot |
| `stream()` | Matn oqimi | Chat, qidiruvsiz |
| `converse()` | Matn oqimi; Claude yo'l-yo'lakay funksiyalarimizni chaqiradi | Chat, akkaunt ma'lumoti bilan |

### Sozlamalar (`.env`)

| O'zgaruvchi | `.env.example` qiymati | Nima uchun |
|---|---|---|
| `ANTHROPIC_API_KEY` | bo'sh | Kalit; bo'sh bo'lsa `LLMUnavailable` |
| `ANTHROPIC_MODEL` | `claude-sonnet-5` | Foydalanuvchi kutayotgan ishlar |
| `ANTHROPIC_MODEL_UNATTENDED` | `claude-haiku-4-5` | Tungi va fon ishlari; bo'sh bo'lsa asosiy model |
| `MONTAGE_ANTHROPIC_MODEL` | `claude-opus-5-5` | Video montaj |
| `ANTHROPIC_*_PRICE_MINOR` | modelga qarab | Narx, million token uchun; **model bilan birga o'zgartiriladi** |

Claude faqat Celery worker'da chaqiriladi, HTTP so'rov ichida emas.

## 2. Ma'lumot bazaga qanday tushadi

Namuna: reklama loyihasi (`app/modules/ads/services/proposal.py`, `build_draft`).

```
build_draft_task (Celery, "agent" navbati)
   → obuna va biznes profili tekshiriladi
   → prompt biznes ma'lumotlari bilan to'ldiriladi
   → Claude → LaunchDraft (JSON)
   → sarf llm_calls ga yoziladi
   → reklama matnlari qayta tekshiriladi (review_copy)
   → _store(): campaign_launches.draft, status = ready
```

1. **Prompt.** `prompt_variables()` biznes nomi, taklif, byudjet, maqsad va qiziqishlarni qo'yadi.
2. **Javob.** Auditoriya, qiziqishlar, reklama matnlari, forma savollari. Sxemaga tushmasa yoki kesilsa, bir marta
   qayta so'raladi; yana bo'lmasa `StructuredOutputError`.
3. **Sarf.** Model, prompt versiyasi, token va narx natijadan oldin alohida commit qilinadi: keyingi qadam
   yiqilsa ham sarf yo'qolmaydi.
4. **Saqlash.** Egasi aytgan narsa (jins, hudud, matn) AI taxminidan ustun turadi.
5. **Xato.** Sababi `error_code` ga yoziladi: `rate_limited`, `schema_error`, `temporary`, `unavailable` va hokazo.

## 3. Boshqa oqimlar

| Oqim | Fayl | Natija qayerda |
|---|---|---|
| Bitta bo'limni qayta yozish | `ads/services/sections.py` | `campaign_launches.draft` |
| Tungi agent | `agent/services/run_agent.py` | `agent_suggestions` |
| Chat | `chat/services/answer.py` | Avval kesh (bo'laklab), oxirida suhbat xabari |
| So'rovnoma tarjimasi | `surveys/services/translate.py` | So'rovnoma va savollarining matni |

Fayllar `app/modules/` ichida.

- **Tungi agent.** Meta takliflarini oddiy qoidalar topadi (`core/agent/rules`). Claude ularni faqat rad etadi yoki
  izohlaydi, yangisini qo'sha olmaydi. O'zgarish egasi tasdiqlagach bajariladi; Meta taklifi bunda yangi raqamlar
  bilan qayta tekshiriladi.
- **Chat.** Kontekstda yo'q raqamlarni `FigureGate` yashiradi. Claude so'ragan o'zgarish faqat tayyorlanadi,
  bajarilmaydi.
- **Tarjima.** Tarjima paytida so'rovnoma o'zgartirilgan bo'lsa, natija yozilmaydi.

## 4. Demo ma'lumotlar (AI emas)

`random` va oddiy `INSERT` bilan 60 kunlik soxta akkaunt yaratiladi (`app/modules/demo/seed.py`). Tashqi tizimga
hech narsa yuborilmaydi.

```bash
python -m tools.demo_seed --email demo@example.com --password '<parol>'   # yaratish
python -m tools.demo_delete --email demo@example.com         # nima o'chishini ko'rsatadi
python -m tools.demo_delete --email demo@example.com --yes   # rostdan o'chiradi
```

## 5. Yangi AI oqim qo'shish

1. `core/agent/prompts/<nom>/v1.md` ga prompt yozing. Bor promptni tahrirlamang, yangi versiya qo'shing.
2. Javob uchun Pydantic sxema yozing.
3. Service'da `with claude() as client: client.structured(...)` ni chaqiring.
4. `LLMError` ni ushlang: `record_llm_error`. Muvaffaqiyatda: `record_llm_result`.
5. Javobni tekshirib saqlang. Chaqiruv davomida qator o'zgargan bo'lishi mumkinligini hisobga oling.
6. Celery vazifasini yozing va endpoint'dan navbatga qo'ying.

## 6. Ochiq masala

`proposal.py` dagi `_ask()` promptning faqat ikkinchi yarmini to'ldiradi. `launch_draft/v19.md` ning 30-qatoridagi
`{{ copy_language }}` esa birinchi yarmida, shuning uchun Claude'ga to'ldirilmagan holda ketadi. Til 191-qatorda
to'g'ri berilgan, ta'siri kichik bo'lishi mumkin. **Ishga tushirib tekshirilmagan, tuzatilmagan.**
