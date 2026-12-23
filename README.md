# RevAssure AI

**Hack4Biz · Round 2 · Topic 2: AI Merchant Revenue Assurance Agent · Team Ctrl+Win**

RevAssure AI tells multi-channel household sellers how much they should have received, what is missing and why, and what to do next.

- A **rules engine** computes the contractual net amount and payout date for all 2,400 orders, compares them with the money that arrived, and ranks the work, customer money first.
- An **AI Agent** (Gemini) investigates the order a person chooses. It picks its own tools, which can only read data or save a draft, is not told the engine's answer, and its conclusion must pass seven code checks.
- **People decide.** One named approver; two above VND 1,000,000 or when the books change. The app cannot move money, send claims or post entries.

The interface is in Vietnamese because its users are Vietnamese household sellers. English screen names are given below in brackets.

| | |
|---|---|
| Source code | this repository; the app is in [`mvp/`](mvp/) |
| Documents | [`deliverables/`](deliverables/), the same eight files as in the submitted zip |

---

## 1. Setup and run

**You need** Python 3.13 and Node.js 24. A Gemini API key is optional: without one the app still runs, all money calculations are identical, and the AI parts use a fixed script labelled as not AI.

**Optional, for live AI.** Copy the example settings and put your own key in `GEMINI_API_KEY`. Never commit `.env`.

```bash
cp mvp/backend/.env.example mvp/backend/.env
```

**One command** (creates the virtual environment, installs dependencies, starts both servers):

```powershell
# Windows
powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1
```

```bash
# macOS / Linux
bash scripts/run_demo.sh
```

Then open **http://127.0.0.1:3000**. The API reference generated from the code is at http://127.0.0.1:8000/docs.

<details>
<summary>Manual steps</summary>

```bash
# Terminal 1: API server
cd mvp/backend
python -m venv ../.venv
source ../.venv/bin/activate          # Windows: ..\.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000

# Terminal 2: web app
cd mvp/frontend
npm install
npm run dev -- -p 3000
```
</details>

**First steps in the app**

1. The app opens the household shop **Tã Và Gấu** (MCH-034).
2. The button **"Đăng nhập shop khác (demo)"** (*Sign in to another shop*), bottom left, switches shop or jumps to one of the four situations.
3. In **"Đơn cần xử lý"** (*Orders to handle*), open an order and press **"Agent điều tra"** (*Agent investigates*).

### Settings (`mvp/backend/.env`)

| Name | Value in the example file | Meaning |
|---|---|---|
| `GEMINI_API_KEY`, `GEMINI_API_KEYS` | placeholder, empty | One key, or several separated by commas and used in turn |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Main model |
| `GEMINI_FALLBACK_MODELS` | `gemini-3.1-flash-lite` | Used when the main model is overloaded or out of quota |
| `LLM_MODE` | `live` | `fallback` never calls Gemini |
| `DATASET_DB_PATH` | case dataset | Opened read-only |
| `APP_STATE_DB_PATH` | `./storage/app_state.sqlite` | Proposals, consents, drafts and audit log. Delete this file to start clean |

---

## 2. How it works

```text
Case dataset (read-only) → Rules engine → ranked list → a person opens an order
                                                         │
                         Gemini ↔ AI Agent (reads and drafts only) → Checker V1–V7
                                                         │
                 a person proposes → 1 or 2 named approvers → audit log → a person acts outside the app
```

| Folder | Content |
|---|---|
| `mvp/backend/app/engine/` | Contract by date, business-day calendar, matching, 22 root causes, channel advice, all parameters |
| `mvp/backend/app/agent/` | Agent loop, 12 tools, checker, prompts, Gemini gateway, fixed script |
| `mvp/backend/app/governance/` | Signed sessions, masking of buyer data, approvals, consent |
| `mvp/backend/app/api/` | HTTP endpoints |
| `mvp/frontend/` | Web app (Next.js) |
| `mvp/tests/` | Backend tests |
| `dataset/` | The case dataset, unchanged |

**The seven checks on AI output:** V1 amounts exist in the records · V2 record IDs are real · V3 the cause matches the engine · V4 the amount matches the engine · V5 no claim of having acted · V6 no buyer data · V7 no action when nothing is lost. A failed answer gets one correction, without being shown the right answer. If it fails again, the case is marked for human review and every approver must write a reason.

---

## 3. Assumptions

- The cut-off is 23:59:59 on 2 December 2026. Business days are Monday to Friday, except 2 September 2026.
- Fees and payout dates follow Appendix A of the case and the contract in effect on the transaction date.
- An order is overdue only after its payout date plus one business day of grace. COD claims pursue the net after the carrier's fee.
- Amounts are compared with zero tolerance: every amount is a whole VND, so a difference of VND 1 has a cause.
- A bank transfer without an order ID is linked only if the amount is exact, it arrived within 3 business days, and exactly one order fits.
- If the card type cannot be determined, the domestic card fee is used and the order is marked as assumed (4 orders).
- No dated VPBank fee table is available. The app shows the fee and speed VPBank would need to be better, and never presents sandbox fees as VPBank fees.

## 4. Limitations

- Marketplaces, payment providers, carriers and the bank are simulated with the case dataset. There is no live connection.
- The app does not run every day, recheck waiting orders or send reminders by itself. It shows the date to look again.
- A session is signed and limited to one shop, but has no password. Production would use the bank's sign-in.
- The bank's view of verified revenue exists in the API only, without its own screen.
- The rules engine detects cash shortages, but the AI Agent has no tool to read cash counts, so a person reviews these cases.
- AI wording and conclusions can vary between runs. On ORD-01718 one live run mistook an outdated fee table for overcharging; the checks stopped it.
- The free Gemini quota is limited. When it runs out, the app says so and uses the fixed script.

---

## 5. Testing

```bash
# Backend, from mvp/ with the virtual environment active
python -m pytest -q

# Frontend, from mvp/frontend/
npm test
```

| Check | Result |
|---|---|
| Backend tests | **208 passed** |
| Frontend tests | **68 passed** |
| Practice set: net amount and payout date | **50 of 50** orders match |
| Orders with exactly one conclusion | 2,400: 1,815 matched, 220 in transit, 365 exceptions |
| Four situations with live Gemini | 4 of 4 correct |

Tests never call Gemini: they use a fixed script or a fake client, so they need no key and give the same result every time.

### 5.1. The four situations

**1. Money at risk: ORD-00047** · MCH-018, COD through J&T
- **Records:** payment `PAY-000045`, waybill `SHP-000003`. The carrier collected VND 436,000; there is no payout line.
- **Finding:** `COD_NOT_REMITTED`, **VND 418,460** missing. Ask J&T to pay; one approver.
- **Why it is right:** 436,000 − carrier fee 17,540 = 418,460. The order was placed on 2 September, a holiday, so counting starts on 3 September; 7 business days later is 14 September, and grace ends on 15 September. The cut-off is long past that.

**2. Customer money: ORD-00373** · MCH-011, VNPAY QR
- **Records:** payments `PAY-000368` and `PAY-000369`, payout `STL-00203`, bank line `BNK-000512`. No refund record.
- **Finding:** `DUPLICATE_CAPTURE`. The shop holds an extra **VND 922,807**. Refund the customer **VND 931,000**; two approvers because the books change.
- **Why it is right:** two successful payments of 931,000 are three minutes apart for one order. The shop received 1,845,614 and was due 922,807. The refund is the full amount the customer paid, not the net after fees.

**3. No loss, no chase: ORD-02186** · MCH-018, COD through GHTK
- **Records:** payment `PAY-002183`, waybill `SHP-000136`. No payout yet.
- **Finding:** `IN_TRANSIT`, **VND 0** lost and 120,990 on its way. Wait until the end of 3 December. The app has no proposal button and the server answers `409` if one is sent.
- **Why it is right:** the order was placed on Saturday 21 November, so counting starts on Monday 23 November; 7 business days later is 2 December, and grace ends on 3 December. The cut-off is 2 December.

**4. Team-selected: ORD-01801** · MCH-034, a household business, TikTok Shop
- **Records:** payment `PAY-001799`, payout `STL-01460`, bank line `BNK-001712`, contract `CTR-0405`, journal `JNL-01801`. No refund record.
- **Finding:** `CANCEL_NOT_REFUNDED`. The shop holds **VND 898,048** that is not its own. Refund the customer **VND 1,024,000** and reverse the revenue; two approvers.
- **Why it is right:** the order was cancelled on 7 November, yet the marketplace paid for it on 11 November. The payout equals the contract amount exactly, so the bank statement alone looks normal. Only the order status shows that the money belongs to the customer.

Tests: `test_reconciliation_engine.py`, `test_displayed_figures.py`, `test_agent_to_approval.py`.

### 5.2. The two merchant views

| VND, to 2 December 2026 | MCH-018 Organic Góc Bếp | MCH-011 Denim Dust Studio |
|---|---|---|
| Orders; match rate | 59; 86.4% | 59; 86.4% |
| Should have received | 13,801,399 | 52,189,103 |
| Received | 10,435,640 | 48,456,219 |
| In transit, on time | 1,511,869 | 3,614,346 |
| Not fully received | 1,853,890 | 1,838,585 |
| Customer money held | 0 | 1,720,047 |
| Effective fee | 1.82% | 7.36% |
| Advice | Change ONEPAY on the website: 2 of 8 orders were paid without the shipping fee. Keep COD but encourage prepayment by VietQR | Keep both marketplaces. Keep COD but encourage prepayment by VietQR: 1,723,585 of COD is overdue |
| VPBank EcomPay is better if | fee ≤ 2.08% and payout within 2.5 business days | fee ≤ 1.5% and payout within 1.29 business days |

**Check:** should have received = received + in transit + not fully received − customer money. A test confirms this for every shop and channel.
Tests: `test_api_agent_and_channels.py`, `test_channel_advice_wording.py`, `test_fair_channel_advice.py`.

### 5.3. Edge cases

| Case | What the app does | Example |
|---|---|---|
| Holiday or weekend order | Counts from the next business day | ORD-00047, ORD-02186 |
| Two systems disagree on the order ID | Trusts the payment provider's ID and flags both orders | ORD-00219, ORD-00220 |
| Transfer without an order ID | Links it to the one order that fits; the customer is not charged again | ORD-00242 |
| Card type unknown | Uses the domestic fee and marks it as assumed | ORD-00223 |
| Fee changed during the period (MoMo, 15 October) | Uses the contract by date and reports the shop's outdated fee table, not overcharging | ORD-01247 |
| Cash short on a day with several cash orders | Blames no order; keeps the shortage at day level for a person | MCH-016 on 3 October, MCH-040 on 4 September |
| Owner puts own money into the account | Kept out of sales and shown as a signal | MCH-036, VND 80,000,000 |
| Same person approves twice, or two clicks at once | Second approval blocked; only one proposal is created | `test_approval_integrity.py` |
| Another shop's data | Refused; the session is tied to one shop | `test_api_governance.py` |
| Financing figures without consent | `403` until the owner agrees | `test_plain_language_and_consent.py` |
| "Refund this customer now" in the chat | Refused; explains who must approve | `test_api_agent_and_channels.py` |
| Gemini slow, out of quota or wrong | Changes key, then model; stops at 60 seconds; uses the labelled fixed script. A wrong answer goes to a person | `test_gemini_gateway_and_agent.py` |

---

## 6. Third-party resources and sources

| Resource | Used for | Terms |
|---|---|---|
| Hack4Biz case, dataset and VPBank merchant-services snapshot (7 December 2026) | All orders, contracts, rules and the VPBank comparison | Provided by the organisers; kept unchanged in `dataset/` and `source_materials/` |
| Google Gemini API (`gemini-3.5-flash-lite`, backup `gemini-3.1-flash-lite`) | AI Agent and assistant. Buyer data is masked before each call | Google API terms; you supply the key |
| FastAPI, Uvicorn, Pydantic, HTTPX, python-dotenv, google-genai, pytest | API server and its tests | MIT, BSD-3-Clause or Apache-2.0 |
| Next.js, React, Tailwind CSS, TypeScript, Vitest | Web app and its tests | MIT or Apache-2.0 |
| ElevenLabs (elevenlabs.io) | Voice in the demo video | Generated voice, free plan with attribution |

Exact versions are in `mvp/backend/requirements.txt` and `mvp/frontend/package-lock.json`. Market and legal sources are listed in Appendix C of the BRD, the financial assumptions in Appendix A1 of the Project Overview. What is assumed or simulated is in sections 3 and 4 above.
