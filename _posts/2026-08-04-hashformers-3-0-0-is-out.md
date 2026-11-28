---
title: "Hashformers 3.0.0 is out!"
date: 2026-08-04 12:30:50 -0300
permalink: /blog/hashformers-3-0-0-is-out/
excerpt: "Hashformers is an open-source Python library that splits hashtags into words using Transformer language models and beam search. Example: #spidermanbrandnewday => # spiderman brand new day It was…"
lang: en
tags:
  - linkedin
linkedin_url: "https://www.linkedin.com/posts/ruanchaves_spidermanbrandnewday-opensource-nlp-activity-7490429048012222466-_as0"
---
<div class="linkedin-post" lang="en" markdown="0">
<p>Hashformers 3.0.0 is out! ✂️</p>
<p>Hashformers is an open-source Python library that splits hashtags into words using Transformer language models and beam search.</p>
<p>Example: #spidermanbrandnewday =&gt; # spiderman brand new day</p>
<p>It was recognized as the state of the art at LREC 2022 and has since been used in several research papers on hashtag segmentation.</p>
<p>Now, Hashformers 3.0.0 is bringing that solid foundation into modern agentic workflows.</p>
<p>What’s new in v3:<br>
• An MCP server for Codex, Claude Code, and other compatible clients<br>
• An Agent Skill for interactive and bulk segmentation<br>
• Resumable, bounded batch jobs over local files<br>
• Automatic selection of language-appropriate Hugging Face models—no manual model research required<br>
• Fast MCP startup through lazy ML-runtime imports</p>
<p>Accuracy and performance improvements include:<br>
• Adaptive CUDA microbatching with automatic out-of-memory recovery<br>
• Optional weighted reciprocal rank fusion across segmenter and reranker results<br>
• Improved Transformers 5 compatibility, device handling, scoring, and beam pruning</p>
<p>Install it:</p>
<p>pip install --upgrade hashformers==3.0.0</p>
<p>With MCP support:</p>
<p>pip install --upgrade "hashformers[mcp]==3.0.0"</p>
<p>GitHub:</p>
<p><a href="https://github.com/ruanchaves/hashformers/">github.com/ruanchaves/hashformers</a></p>
<p>PyPI:</p>
<p><a href="https://pypi.org/project/hashformers/">pypi.org/project/hashformers</a></p>
<p>If you work with multilingual NLP or agentic text-processing pipelines, I’d love to hear what you build with it.</p>
</div>
<p class="linkedin-post__origin" markdown="0"><small>Originally posted on <a href="https://www.linkedin.com/posts/ruanchaves_spidermanbrandnewday-opensource-nlp-activity-7490429048012222466-_as0">LinkedIn</a>.</small></p>
