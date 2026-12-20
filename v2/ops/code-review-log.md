# Nightly code review log

Newest first. Written by `v2/ops/nightly_review.py`; read by people, who decide what to fix.

## Sun 20 Dec 2026

Baseline review of `v2/api/mise_v2/ai.py`, `v2/api/mise_v2/chat.py`, `v2/api/mise_v2/api_v2.py`, `v2/api/mise_v2/kitchen.py`, `v2/api/mise_v2/risk.py`. Model claude-sonnet-5-5, 32,976 tokens in, 3,001 out, $0.096.

The AI layer, chat helper, kitchen agent and risk code are mostly well structured. Model calls go through ai.model(), and changes are applied through rules.py after a Confirm. I found a few real gaps, listed in the findings: one way to change the member's plan without Confirm, concurrent Confirm, kitchen re-drafting, and uncaught errors. This is from reading the code only; I did not open the project rules or rules.py, and I did not check tests.

**Findings:** 1 high, 4 medium, 2 low.

- **HIGH** `v2/api/mise_v2/chat.py:330`: update_taste_profile changes default format without Confirm. When default_format is passed, the tool calls rules.update_plan immediately. That changes how all the member's future dinners arrive and skips the propose, Confirm flow. The system prompt also says format switches must go through propose_changes. *Fix:* Remove default_format from this tool and handle it only as a confirmed change through propose_changes.
- **MEDIUM** `v2/api/mise_v2/api_v2.py:128`: Confirming a proposal twice can apply it twice. chat_action reads action.status without a row lock. Two concurrent Confirm requests, such as a double-click, can both see 'pending' and both apply the changes. That can mean duplicate adds, or a pause being applied twice. *Fix:* Load the PendingAction with with_for_update() or use an atomic UPDATE ... WHERE status='pending' before applying.
- **MEDIUM** `v2/api/mise_v2/api_v2.py:139`: Confirm loop only catches DinnerError. apply_change can also raise KeyError or ValueError, for example from a bad date or an unknown change type. Those escape the loop and return a 500. The action stays pending, and earlier changes in the loop may or may not be committed. *Fix:* Catch (DinnerError, ValueError, KeyError) per change, as propose_changes does, and report each failure to the member.
- **MEDIUM** `v2/api/mise_v2/api_v2.py:300`: Kitchen draft can create a second run after approval. kitchen_draft doesn't check for an existing 'sent' run on that date. draft_run only reuses a 'draft' row, so re-drafting after approval creates a new draft. Approving it deducts pantry stock a second time and re-sends supplier orders. *Fix:* Reject drafting when a sent run already exists for that night, or reuse and block on it.
- **MEDIUM** `v2/api/mise_v2/chat.py:478`: Embedding failure in end_chat breaks ending a chat. index_chat calls ai.embed_passages outside the try/except. If fastembed fails to load, for example because the model download fails, chat_new returns a 500 and the member can't start a new chat. *Fix:* Wrap indexing in a try/except that logs the failure and still ends the chat.
- **LOW** `v2/api/mise_v2/chat.py:470`: Fallback 'no AI summary' text is stored as the chat summary. That placeholder text is later fed into member_context as 'Summary of their last chat', which can mislead the model. It is also shown in the member's profile page. *Fix:* Store the summary as None and index only the transcript when the AI is unavailable.
- **LOW** `v2/api/mise_v2/ai.py:96`: Spending cap only checked once per turn. The budget is checked in model(), but a chat agent can make up to 16 model calls in one turn. A turn that starts just under the cap can overshoot it. *Fix:* Re-check the cap in CostLogger.on_llm_end, or track the running total against the remaining budget.
