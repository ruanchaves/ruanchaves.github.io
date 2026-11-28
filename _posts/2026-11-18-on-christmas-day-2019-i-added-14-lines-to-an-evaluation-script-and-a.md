---
title: "On Christmas Day 2019 I added 14 lines to an evaluation script, and a model's score went from 0.52 to 0.59"
date: 2026-11-18 11:52:09 -0300
permalink: /blog/on-christmas-day-2019-i-added-14-lines-to-an-evaluation-script-and-a/
excerpt: "I hadn't retrained anything. The script had been looking words up in a form the model never saw. The repository held Portuguese word embeddings. Its evaluation script scored them on ASSIN, a sentence…"
lang: en
tags:
  - linkedin
linkedin_url: "https://www.linkedin.com/posts/ruanchaves_on-christmas-day-2019-i-added-14-lines-to-activity-7528832426593288192-Wkkt"
image: "/images/blog/2026-11-18-on-christmas-day-2019-i-added-14-lines-to-an-evalu.jpg"
---
<div class="linkedin-post" lang="en" markdown="0">
<p>On Christmas Day 2019 I added 14 lines to an evaluation script, and a model's score went from 0.52 to 0.59.</p>
<p>I hadn't retrained anything. The script had been looking words up in a form the model never saw.</p>
<p>The repository held Portuguese word embeddings. Its evaluation script scored them on ASSIN, a sentence similarity benchmark, by looking up each word exactly as it appeared in the sentence.</p>
<p>The embeddings had been trained on text that went through a cleaning function first. The evaluation never called it. Each miss was swapped for 'unk', and the similarity was computed over that.</p>
<p>I ran the same cleaning on both sentences before the lookup. That 0.52 was the Pearson correlation of FastText skip-gram with 1000 dimensions, and its MSE dropped from 0.59 to 0.50 too. Every other embedding evaluated went up or stayed where it was. The maintainer merged it the same day and called it a severe bug in the evaluation procedure.</p>
<p>I documented the fix in a paper, "Portuguese Language Models and Word Embeddings: Evaluating on Semantic Similarity Tasks", which was peer reviewed, published and presented at PROPOR 2020 in Évora, Portugal.</p>
<p>Language model evals break the same way. What I'd carry from that script into an LLM project:</p>
<p>• Give the eval exactly what training gave the model, down to the chat template, the system prompt and the text cleaning. In RAG, normalise the query the way you normalised the documents before indexing them.</p>
<p>• Count every silent fallback: unknown tokens, truncated prompts, empty retrievals, answers your parser couldn't read. That script swapped in 'unk' and carried on, and nothing it printed said how often.</p>
<p>• When a score looks low, read twenty inputs as the model receives them before you change the model.</p>
<p>• When you fix an eval, keep the old behaviour runnable. I left it as the default, with the fix behind clean=True, so the numbers the embeddings were first published with can still be reproduced.</p>
<p>What's the smallest harness fix that moved one of your scores?</p>
<figure class="linkedin-post__image"><img src="/images/blog/2026-11-18-on-christmas-day-2019-i-added-14-lines-to-an-evalu.jpg" alt="Card with two before-and-after rows: Pearson 0.52 to 0.59 and MSE 0.59 to 0.50, captioned &quot;Same embeddings, fixed eval script&quot;." loading="lazy"></figure>
</div>
<p class="linkedin-post__origin" markdown="0"><small>Originally posted on <a href="https://www.linkedin.com/posts/ruanchaves_on-christmas-day-2019-i-added-14-lines-to-activity-7528832426593288192-Wkkt">LinkedIn</a>.</small></p>
