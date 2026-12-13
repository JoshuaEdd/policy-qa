# Write-up: Company Policy Q&A Assistant

## Results

On the final evaluation run, every one of the 15 test questions was answered by `openai/gpt-oss-120b` on Groq, the primary provider. None of them needed a fallback or a citation retry.

| Outcome | Count |
|---|---|
| Correct answers | 12 / 12 |
| Correct refusals (pension, dog, stock options) | 3 / 3 |
| Failures | 0 |

The keyword grader in `scripts/evaluate.py` first scored Q2 and Q7 as `partially_correct`. I checked both against the policies, and both answers are right. The model had written a narrow no-break space (U+202F) in "31 March" and "24 hours", and the grader's substring match only accepts a normal space. I corrected those two outcomes in `results.csv` and explained each one in the notes column. I did not change any answer text.

Both multi-document questions were answered and cited correctly:
- **Q11:** NGN 70,000 is within the NGN 80,000 domestic hotel limit, and because it is above NGN 50,000 it needs line manager and Finance approval. It cites Business Travel §4 and Expense Reimbursement §3.
- **Q12:** 50% of NGN 300,000 = NGN 150,000 is owed, and unused leave is paid out at the basic daily rate. It cites Learning and Development §4 and Annual Leave §6.

## Where it failed

**(a) Q12 arithmetic.** On an earlier run with Gemini, Q12 was `partially_correct`. The answer said the employee must repay "50%" of the cost but never worked out the amount, NGN 150,000. I kept the answer key strict: an employee asking "what do I owe" needs the figure, not the rule. Instead I added a rule to the system prompt: when the policy gives a percentage or rate, calculate the resulting amount and state it, for example "50% of NGN 300,000 = NGN 150,000". After that change, Q12 was graded correct, including on the final run.

**(b) Provider failures.** Most of the failures during development came from the model providers, not from retrieval or the prompt:
- The Gemini free tier allows 20 requests per day per model. Running the 15-question evaluation a few times used that up, and later calls returned HTTP 429.
- Gemini 3.5 sometimes timed out (the client timeout is 25 s) and once returned HTTP 503.
- My Groq account did not have access to `llama-3.3-70b-versatile`, which returned HTTP 404. I switched the Groq model to `openai/gpt-oss-120b`.

I handled these failures with the provider chain (`LLM` → `LLM2` → `LLM3`), where any failure falls through to the next provider. Using two Gemini models gives two separate daily quotas. When every provider failed, the API returned HTTP 500 with the error from each provider, and `evaluate.py` recorded the question as a failed request. On one earlier run, four questions (Q8, Q10, Q11, Q13) failed this way. None of them was turned into a fake "not covered" refusal, which would have looked like a correct refusal for the out-of-scope questions.

**(c) The final run.** No question failed on the final run. The only problems were the two grading errors described above. There was one environment issue as well: on a Windows console, `evaluate.py` crashed while printing an answer that contained a non-breaking hyphen (U+2011), because the console uses cp1252. Setting `PYTHONIOENCODING=utf-8` fixed it. The service itself was not affected.

## What I would improve

- **Query decomposition.** I split multi-part questions with a regex (on `?`, `.`, `;` and "and" followed by a question word). It works for this test set, but it misses parts joined in other ways. A cheap model call that rewrites the question into sub-questions would be more robust.
- **Computing figures in code.** The model now does the percentage arithmetic because a prompt rule tells it to. That arithmetic is reliable for 50% of 300,000, but not guaranteed. I would extract the numbers and the rule, calculate the result in code, and have the model only phrase the answer.
- **A reranker.** A cross-encoder over the fused BM25 and embedding results would let me send fewer, better sections to the model than the current TOP_K = 8.
- **A larger test set.** Fifteen questions is small. I would add paraphrases of every question, more multi-document questions, and trick refusals: questions close to a covered topic but not answered, like asking about paternity leave when only maternity leave is defined.
- **Model-as-judge grading.** The keyword grader mis-graded two correct answers on the final run because of Unicode spaces. Normalising Unicode whitespace in the grader would fix that case. Beyond that, I would run a model-based judge alongside it and flag any disagreement for manual review.
- **Answer quality across models.** Gemini and gpt-oss-120b phrase answers differently and follow the arithmetic rule differently. Because the fallback chain can switch models mid-evaluation, results can vary between runs. I would run the evaluation per provider and record the model with each answer.

## Known limitations

- **Keyword grading can mis-grade.** It missed correct answers here, and it could also pass an answer that contains the right keywords in a wrong statement.
- **Refusal depends partly on model judgement.** Citation verification guarantees that every returned quote exists in the policies. It cannot guarantee that the model refuses when it should, or that the answer text follows from the quotes.
- **English only.** The stop-word list, the stemmer and the embedding model are all English.
- **No conversation memory.** Every question is answered on its own.
- **No authentication or rate limiting** on the API.
- **The index lives in memory** and is rebuilt from `policies/` at every startup, so policy changes need a restart.
