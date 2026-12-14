# Switching the AI model (Claude) on and off

Updated 10 December 2026.

u-FIR works fully without an AI model. Everything you have seen so far ran on fixed rules and templates on this laptop, free, with nothing sent anywhere. This page explains how to switch Claude on for a short, paid test, how much it may cost, and how to switch it off again.

Nothing here has been run yet. Claude has never been called from u-FIR. Only you switch it on.

## What changes when Claude is on

Claude is used only when someone clicks one of these. Nothing runs in the background.

| Where | Without Claude (today) | With Claude |
|---|---|---|
| **Assistant** | Fixed rules read the question. They cover the question types on the screen, in English. | Claude reads any question, in English or Telugu, picks the look-ups, and writes the reply. Every figure still comes from the same look-ups into the records. |
| **Case page, charge sheet or case diary: "Draft the account with AI"** | Greyed out. | Claude writes the one paragraph that tells what happened, from that case's entry only. u-FIR lists any figure in it that is not in the entry, and the officer edits it. The rest of the paper stays in the department's format. |
| **Case page: Summary, "Generate"** | A summary filled from the case by a template. | Claude writes the summary from the case's facts and documents. |
| **Case page: Suggested sections, "Suggest"** | Sections ranked from the station's own practice, with a fixed explanation. | The same ranked list; Claude writes the explanation for each in plain words. It cannot add a section that is not in u-FIR's list. |

The FIR itself is never written by AI: it is the informant's statement.

Each reply on the Assistant says who answered: **"Answered by fixed rules (no AI)"** or **"Answered by AI model claude-opus-5-5"**. If Claude fails (no internet, key wrong, limit reached), the fixed rules answer instead and the screen says why.

## What it costs, and the hard stop

- Using Claude from a program is billed by Anthropic as **API use**. This is separate from a Claude Max plan: the Max plan does not pay for it. You need a Claude Console account with a little credit (console.anthropic.com).
- u-FIR uses **Claude Opus 5.5** for these tasks. Its list price is $4 per million words-pieces ("tokens") read and $20 per million written.
- A rough estimate for one Assistant question: **5 to 15 US cents** (it reads u-FIR's instructions and the look-up results, often in two or three rounds). A drafted paragraph or a summary: a few cents each. So **$1 covers roughly 8 to 15 questions** plus a few drafts. A handwritten or Telugu page read by the AI model: **7 to 11 US cents** (measured on four made-up pages on 11 December 2026); reading the same picture again is free, because the reading is kept on the laptop. These are estimates; the real figure is shown on screen as you go (below).
- **Hard stop:** u-FIR adds up the cost of every call it makes. Once the total reaches the limit (set to **$2.00** since 11 December), it refuses to make another call, and the fixed rules answer instead. The limit is checked before every single call.
- The header chip shows the spend while Claude is on, for example **"AI: claude-opus-5-5 · $0.12 of $1.00"**.
- Cheaper option, your choice: Claude Haiku 5.5 costs about one fortieth as much. It is less capable at reading free questions. To use it for chat and drafting, set `UFIR_MODEL_REASONING=claude-haiku-5-5` in the same file. We have not tested it.

## What leaves the laptop

When Claude is on, the question and the records the look-ups return (counts, case details, masked accused labels as they appear in the department's test data) are sent to Anthropic's servers to produce the answer. For the test data that is acceptable; for real records the department must first agree that a cloud AI service may be used (question 4 in `briefing_questions.md`). An on-premises model is the alternative u-FIR also supports.

## Switching it on (about 5 minutes)

1. **Get a key.** Sign in at console.anthropic.com, add a small amount of credit (for example $5), and create an API key under **API keys**. Copy it; it starts with `sk-ant-`.
   (Another way, without a key: install Anthropic's `ant` tool and run `ant auth login` once, which signs this laptop in through the browser. The `ant` tool is not installed on this laptop today, so the key is the simpler route. If you do use `ant` from inside Claude Code and Claude Code warns that its own `/login` is expiring, run `/login` first, otherwise Claude Code itself may switch to that sign-in and bill the conversation to the Console account.)
2. **Make the settings file.** In the main project folder (the one with `README.md`), copy `.env.example` to a new file named `.env`. Open `.env` in Notepad and set these lines:

   ```
   UFIR_LLM_PROVIDER=claude
   UFIR_PAID_API_APPROVED=true
   UFIR_SPEND_LIMIT_USD=1.00
   ANTHROPIC_API_KEY=sk-ant-...your key...
   ```

   Save. The `.env` file stays on this laptop; it is never shared or committed.
3. **Check before spending anything.** In the `backend` folder run:

   ```
   .venv\Scripts\ufir ai-status
   ```

   It makes no call to Claude. You should see `AI model: claude`, `Paid calls approved: True`, `Anthropic key: in .env`, `Spent so far: $0.0000 of the $1.00 limit` and **`Ready for Claude: yes`**.
4. **Restart u-FIR.** Stop the server (Ctrl+C in its window) and start it again:

   ```
   .venv\Scripts\uvicorn ufir.api:app --port 8000
   ```

5. **Check the screen.** The header chip now reads "AI: claude-opus-5-5 · $0.00 of $1.00". On the Assistant page the box says "AI model: on". Ask one question, look at "Answered by", and watch the chip.

## Switching it off

Open `.env` and change the first two lines back:

```
UFIR_LLM_PROVIDER=offline
UFIR_PAID_API_APPROVED=false
```

Restart the server. The chip reads "AI: off (fixed rules)". (Changing only `UFIR_PAID_API_APPROVED` to `false` also stops every paid call at once, even without a restart; the Assistant then falls back to the fixed rules and says so.)

## Suggested test (under $1)

In this order, signed in as **SHO, Korukonda** on the department test data:

1. Assistant: `How many cases under section 7-B in 2026?` The answer should be 246, the same as with the fixed rules.
2. Assistant: `Which three villages had the most cases this year, and how many litres were seized in each?` (a free question the fixed rules do not cover).
3. Assistant, in Telugu: `గడరాడ గ్రామంలో ఎన్ని కేసులు ఉన్నాయి?` ("How many cases in Gadarada village?"). Expected: 32.
4. Assistant: `Tell me about case 3374/2025`, then `What is the penalty for the sections charged in it?` (a follow-up question).
5. A case page: charge sheet, **Draft the account with AI**. Read the paragraph, and check the list of figures u-FIR could not find in the entry.

Then check the chip, and switch Claude off again if you are done.
