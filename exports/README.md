# Hugging Face model evaluation runs

These 24 ChatComp transcripts were collected on December 26–27, 2026 through Hugging Face Inference Providers. For a single-answer comparison, use the 21 **Single reply** rows. Two attempts have no recorded assistant reply. The last conversation includes follow-up questions.

Each prompt ID identifies an exact pair of system and first user messages. Compare the same ID for identical input. A1 and A2 vary by trailing whitespace in the user prompt. C1 and C2 vary by one final punctuation character in the system prompt.

Model and provider labels come from the filenames. They do not verify the served revision, quantization, or routing. Each run links to the original Markdown with whitespace preserved. To inspect it locally without calling a provider, use `chatcomp.formats.load` with a `pathlib.Path`.

| Run | Prompt | Model label | Provider label | Result |
| --- | --- | --- | --- | --- |
| [20261226-210635](20261226-210635._qwen4-35B-A3B-venice.md) | A1 | Qwen4-35B-A3B | venice | Single reply |
| [20261226-211852](20261226-211852._qwen3-8-27B-coreweave.md) | A1 | Qwen3.8-27B | coreweave | Single reply |
| [20261226-213143](20261226-213143._qwen4-35B-A3B-coreweave-HF16.md) | A1 | Qwen4-35B-A3B | coreweave | Single reply |
| [20261226-213512](20261226-213512._qwen3-Coder-30B-A3B-Instruct-amazon-bedrock.md) | A1 | Qwen3-Coder-30B-A3B-Instruct | amazon-bedrock | Single reply |
| [20261226-214042](20261226-214042._qwen4-35B-A3B-venice-run2-2.md) | B1 | Qwen4-35B-A3B | venice | Single reply |
| [20261226-222151](20261226-222151._qwen4-35B-A3B-amazon-bedrockHF16-run2-2.md) | B1 | Qwen4-35B-A3B | amazon-bedrock | No reply |
| [20261226-222339](20261226-222339._qwen4-35B-A3B-coreweave-HF16-2-2.md) | B1 | Qwen4-35B-A3B | coreweave | Single reply |
| [20261226-222444](20261226-222444._qwen3-8-27B-coreweave-2-2.md) | B1 | Qwen3.8-27B | coreweave | Single reply |
| [20261226-222538](20261226-222538._qwen3-Coder-30B-A3B-Instruct-amazon-bedrock2-2gold.md) | B1 | Qwen3-Coder-30B-A3B-Instruct | amazon-bedrock | Single reply |
| [20261226-222634](20261226-222634._qwen4-35B-A3B-venice-run3-3.md) | C1 | Qwen4-35B-A3B | venice | Single reply |
| [20261226-230535](20261226-230535._qwen3-8-27B-coreweave3-3.md) | C1 | Qwen3.8-27B | coreweave | Single reply |
| [20261226-230758](20261226-230758._qwen3-8-27B-coreweave-3-3.md) | C1 | Qwen3.8-27B | coreweave | Single reply |
| [20261226-230946](20261226-230946._qwen3-Coder-30B-A3B-Instruct-amazon-bedrock3-3.md) | C1 | Qwen3-Coder-30B-A3B-Instruct | amazon-bedrock | Single reply |
| [20261227-000635](20261227-000635.GLM-5-4-amazon-bedrock3-3.md) | C2 | GLM-5-4 | amazon-bedrock | Single reply |
| [20261227-001142](20261227-001142.Muse-Glimmer-1-5-30B-deepinfra3-3.md) | C2 | Muse-Glimmer-1-5-30B | deepinfra | Single reply |
| [20261227-001957](20261227-001957.Kimi-k3-1-PRO-amazon.md) | C2 | Kimi-k3-1-PRO | amazon | Single reply |
| [20261227-002109](20261227-002109.Kimi-k3-1-PRO-kt.md) | C2 | Kimi-k3-1-PRO | kt | Single reply |
| [20261227-002411](20261227-002411.Kimi-k3-1-PRO-interact-vllm.md) | C2 | Kimi-k3-1-PRO | interact-vllm | No reply |
| [20261227-002501](20261227-002501.Kimi-k3-1-PRO-inferact-vllm.md) | C2 | Kimi-k3-1-PRO | inferact-vllm | Single reply |
| [20261227-002832](20261227-002832.gpt-oss-20b-grok.md) | C2 | gpt-oss-20b | grok | Single reply |
| [20261227-003027](20261227-003027.gpt-oss-20b-coreweave.md) | C2 | gpt-oss-20b | coreweave | Single reply |
| [20261227-003115](20261227-003115.gpt-oss-20b-amazon.md) | A2 | gpt-oss-20b | amazon | Single reply |
| [20261227-003247](20261227-003247.Kimi-k3-1-PRO-inferact-vllm-atelet1-1.md) | A2 | Kimi-k3-1-PRO | inferact-vllm | Single reply |
| [20261227-003529](20261227-003529.Muse-Glimmer-1-5-30B-deepinfra1-1-atelet.md) | A2 | Muse-Glimmer-1-5-30B | deepinfra | 5 replies |
