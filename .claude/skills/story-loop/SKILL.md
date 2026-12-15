---
name: story-loop
description: "Use when writing, auditing, or rewriting short-form scripts, hooks, captions, threads, or video intros. Applies the four-beat dopamine loop (stakes, big question, head fake, re-hook) and marks the exact lines where a viewer will skip."
version: 1.0.0
author: ZubxVcs
license: MIT
metadata:
  hermes:
    tags: [storytelling, hooks, scripts, short-form, retention, copywriting]
---

# Story Loop

People do not skip boring videos. They skip *finished* ones. This skill keeps one question open from the first second to the last, so the viewer never reaches a stopping point.

Four beats, in order, repeating:

1. **Stakes** - a specific person, something they can lose, a clock.
2. **Big question** - enough context that the viewer asks one question themselves.
3. **Head fake** - the script confirms the obvious answer, then breaks it.
4. **Re-hook** - the moment the loop closes, a new question opens in the same sentence.

One loop holds a 15 second clip. A 60 second video runs two or three, chained re-hook to stakes.

## When to use

- Drafting or rewriting a hook, short video script, Reels/TikTok/Shorts narration, or a thread opener.
- Auditing a finished script for where retention dies.
- Turning a flat explanation into a narrative without inventing facts.

Not for long-form articles (use section-level loops instead), not for technical documentation, and never for adding drama to something that did not happen.

## Operating rules

1. **One open question at a time.** If two are open, the viewer picks the easier one and the story loses.
2. **Stakes before information.** No number, feature, or claim until the viewer knows what it costs to fail.
3. **The head fake must be fair.** The clue was visible; the viewer just misread it. If it comes from nowhere, it reads as a lie, not a twist.
4. **Re-hook in the payoff sentence**, not after it. A pause between loops is an exit.
5. **Every beat carries a concrete detail.** "A truck driver in Surabaya" beats "a professional". Specifics are what make the next prediction feel possible.
6. **One loop per 8 to 12 seconds** of speech. Faster feels frantic, slower lets attention drift.

## Beat templates

### 1. Stakes

Open on a person mid-problem with a deadline, not on a topic.

```
[Person] has [specific thing to lose] and [time or condition] before it happens.
```

Weak: "Storytelling is important for content creators."
Strong: "His video had 40 views, and the client call was in six hours."

Failures: company as the protagonist, abstract nouns, no clock.

### 2. Big question

Give exactly enough to make one question load-bearing, then withhold it.

```
The only thing that changed was [detail]. Which should not have mattered.
```

The question must be askable in one sentence by a viewer who saw three seconds. If they would ask a follow-up instead of one question, cut context until they would not.

### 3. Head fake

Confirm the cheap answer first, briefly, then break it with evidence already on screen.

```
So the fix is [obvious answer]. It was not. [Rewind to the clue they saw and ignored.]
```

Failures: twist without a planted clue, twist that contradicts a stated fact, twist that only exists to be shocking.

### 4. Re-hook

Close the loop and open the next one in a single line, then continue.

```
That is why [loop answer]. Which is also why [new person or consequence] is about to [new risk].
```

Weak re-hook: "So that's how it works. Follow for more." That closes everything.

## Audit mode

When given an existing script, do not rewrite first. Map it.

1. Number the script by sentence.
2. Mark each sentence: `STAKE`, `Q` (opens a question), `Q-` (closes one), `FAKE`, `RE`, or `DEAD`.
3. `DEAD` is any sentence a viewer could skip without losing the story. Every DEAD line is a retention leak.
4. Report: the first DEAD line, any stretch longer than 12 seconds with no `Q`, and any `FAKE` without a planted clue.
5. Only then rewrite the DEAD lines and the loop transitions, keeping the author's facts, numbers, and voice.

Output shape:

```
sentences: 14
loops: 2 (Q at 3 and 9, both closed)
first leak: sentence 6, 14 s with no open question
unfair twist: sentence 11 (no clue planted earlier)
rewrite: 6, 11, 12
```

## Rewrite mode

1. Extract the load-bearing fact or number. That is the payload.
2. Choose the person who pays for it being wrong. That is the protagonist.
3. Write beat 1 with a clock.
4. Write beat 2 so the payload becomes the answer to a question the viewer already asked.
5. Plant one clue the viewer will misread, then land beat 3 on that clue.
6. Chain beat 4 into the next loop or end on the payload if there is nothing after.

Keep the original length within 15 percent unless asked otherwise.

## Quality gate

Before returning a script, confirm:

- The first sentence names a person with something at risk.
- A viewer can state the open question after three seconds.
- No gap between loops exceeds one sentence.
- The twist is supported by a clue stated or shown earlier.
- Nothing was invented: every number, quote, and event traces to the source given.
- Reading it aloud, no sentence exists only to sound dramatic.

## Do not

- Do not add fake statistics, fake quotes, or invented anecdotes to raise the stakes.
- Do not stack three rhetorical questions in the hook; that is a list, not a loop.
- Do not use "nobody talks about this" as stakes. It is a claim, not a risk.
- Do not end on a cliffhanger that the video never pays off; the next loop must be inside the same piece unless the format is episodic.