---
library_name: transformers
license: other
license_name: openmdw-1.1
license_link: https://openmdw.ai/license/1-1/
pipeline_tag: text-generation
language: [en]
tags: [nvidia, pytorch, nemotron-labs, dory]
datasets: [nvidia/nemotron-post-training-v3, nvidia/nemotron-pre-training-datasets]
track_downloads: true
title: NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16
date created: Monday, December 28th 2026, 11:40:59 am
date modified: Monday, December 28th 2026, 5:11:52 pm
---

# NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16

<div align="center" style="line-height: 1;">
  <a href="https://developer.nvidia.com/nemotron" target="_blank" style="margin: 2px;">
    <img alt="Homepage" src="https://img.shields.io/badge/🏠Nemotron Developer Page-Learn More Here!-536af5?color=76B900&logoColor=white" style="display: inline-block; vertical-align: middle;"/>
  </a>
  <a href="https://discord.gg/9xpKQtVvrk" target="_blank" style="margin: 2px;">
    <img alt="Discord" src="https://img.shields.io/badge/Discord-NVIDIA%20AI%20Developer-7289da?logo=discord&logoColor=white&color=7289da" style="display: inline-block; vertical-align: middle;"/>
  </a>
</div>

<div style="text-align: center; line-height: 1;">
  <a href="https://openmdw.ai/license/1-1/" style="margin: 2px;">
    <img alt="License" src="https://img.shields.io/badge/License-OpenMDW--1.1-f5de53" style="display: inline-block; vertical-align: middle;"/>
  </a>
</div>

<div align="center">
  <img src="dory_logo.jpeg" alt="Dory logo" width="400">
</div>

## Model Summary

| | |

|-:-----------------------|-:------------------------------------------------------|

| **Total Parameters** | 4B |

| **Architecture** | Looped hybrid gated delta product (GDP) language model |

| **Precision** | BF16 |

| **Context Length** | Up to 256K tokens |

| **Supported Languages** | English |

| **Best For** | General-purpose reasoning on a small footprint |

| **License** | [OpenMDW License Agreement, version 1.1](https://raw.githubusercontent.com/OpenMDW/OpenMDW/refs/heads/main/1.1/LICENSE.OpenMDW-1.1) |

| **Release Date** | December 22, 2026 |

<!--
**Data Freshness:**

* The pre-training data has a cutoff date of TODO.
* The post-training data has a cutoff date of TODO.
-->

**NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16** is a 4B-parameter looped language model developed by NVIDIA. Built on a hybrid Gated DeltaProduct (GDP) and attention architecture and trained with Elastic Latent Recurrence, Dory2.0 scales inference compute by repeatedly applying a shared block of layers, increasing computation per token without adding parameters. The loop count can be adjusted during inference, allowing a single checkpoint to serve different compute budgets. In our evaluations, additional loops improve reasoning accuracy while reducing the number of generated tokens, enabling Dory2.0 to compete with substantially larger models. This model is ready for commercial or non-commercial use.

**Blog:** [Dory2.0 4B: A Looped Language Model That Teaches Itself](https://research.nvidia.com/labs/nemotron/dory2.0/)

**Paper:** [One Model to Loop Them All: Elastic Latent Recurrence for Language Models](https://arxiv.org/abs/2610.12582)

<div align="center">
  <img src="./dory_arch_overview.png" alt="Dory2.0 architecture: token embedding, a 14-layer input block, a 24-layer shared block run k times, a 14-layer output block and the LM head" width="800">
  <br>
  <em>Dory2.0 Architecture. The shared recurrent block runs k times, with k from 1 to 4 chosen per request. Each loop adds back the input block's output h<sup>in</sup> and receives loop conditioning c<sub>i</sub>, which encodes its position and the loop budget.</em>
</div>

## Highlights

* **Elastic Inference Compute:** Adjust the loop count per request to balance accuracy and compute using a single checkpoint, without retraining or switching models. From one to four loops, AIME25 rises from 74.8 to 94.6 and SWE-bench Verified from 47.1 to 65.5.
* **Strong Accuracy at 4B:** At four loops, Dory2.0-4B achieves the highest score among the compared models on τ³-Banking, AIME25, AIME26, IMO-AnswerBench and AA-LCR, including models with substantially more parameters (see [Benchmarks](#benchmarks)).
* **Token-Efficient Reasoning:** With looping, the model needs fewer generated tokens to solve a task. Extra computation per token goes into thinking in latent space rather than into longer outputs.
* **Lower Cost per Solved Task:** Shorter outputs and higher task completion rates can offset the additional computation per token. At two loops, Dory2.0 reduces the cost per solved task on most of the benchmarks compared with one loop.
* **Memory-Efficient Looping:** Dory2.0 supports last-loop key-value (KV) caching, which keeps a single cache per recurrent attention layer. When enabled, attention KV memory stays at the one-loop footprint, regardless of the inference loop count.
* **Self-Speculative Decoding:** The same checkpoint drafts tokens at one loop and verifies them at a higher loop count, accelerating decoding without a separate draft model.
* **Multiple Formats:** The model is available in BF16, NVFP4 and GGUF formats.

## License/Terms Of Use

**Governing Download Terms:** Use of this model is governed by the [OpenMDW-1.1 model license](https://openmdw.ai/license/1-1/).

## Benchmarks

<div align="center">
  <img src="./dory_benchmark_table.png" alt="Dory2.0-4B benchmark results at K=1 to 4 loops versus Qwen3.5 4B, Qwen3.5 9B, Gemma4 12B, Gemma4 26B-A4B and Qwen3.6 35B-A3B" width="800">
</div>

<details>
<summary>Benchmark numbers as a table</summary>

<table>
  <thead>
    <tr>
      <th rowspan="2" align="left">Category</th>
      <th rowspan="2" align="left">Benchmark</th>
      <th colspan="4" align="center"><div align="center">Dory2.0-4B</div></th>
      <th rowspan="2">Qwen3.5 4B</th>
      <th rowspan="2">Qwen3.5 9B</th>
      <th rowspan="2">Gemma4 12B</th>
      <th rowspan="2">Gemma4 26B-A4B</th>
      <th rowspan="2">Qwen3.6 35B-A3B</th>
    </tr>
    <tr>
      <th>K=1</th>
      <th>K=2</th>
      <th>K=3</th>
      <th>K=4</th>
    </tr>
  </thead>
  <tbody>
    <tr><td rowspan="3">Agentic</td><td>GDPval (knowledge work, Elo)</td><td align="center">651</td><td align="center">878</td><td align="center">941</td><td align="center">943</td><td align="center">424</td><td align="center">546</td><td align="center">657</td><td align="center">752</td><td align="center"><b>987</b></td></tr>
    <tr><td>τ³-Banking</td><td align="center">10.7</td><td align="center">18.4</td><td align="center"><b>20.0</b></td><td align="center">19.7</td><td align="center">5.0</td><td align="center">7.2</td><td align="center">8.6</td><td align="center">13.7</td><td align="center">9.5</td></tr>
    <tr><td>Terminal-Bench 2.1</td><td align="center">14.5</td><td align="center">25.8</td><td align="center">30.8</td><td align="center">30.1</td><td align="center">14.9</td><td align="center">24.2</td><td align="center">24.6</td><td align="center">35.1</td><td align="center"><b>43.4</b></td></tr>
    <tr><td rowspan="2">Knowledge</td><td>HLE (Humanity's Last Exam)</td><td align="center">8.5</td><td align="center">13.7</td><td align="center">15.7</td><td align="center">15.8</td><td align="center">11.3</td><td align="center">15.4</td><td align="center">13.7</td><td align="center">17.8</td><td align="center"><b>19.2</b></td></tr>
    <tr><td>GPQA (graduate-level science)</td><td align="center">65.7</td><td align="center">72.5</td><td align="center">74.6</td><td align="center">75.6</td><td align="center">77.7</td><td align="center">80.9</td><td align="center">73.4</td><td align="center">80.4</td><td align="center"><b>85.4</b></td></tr>
    <tr><td rowspan="3">Math</td><td>AIME25</td><td align="center">74.8</td><td align="center">91.4</td><td align="center">93.2</td><td align="center"><b>94.6</b></td><td align="center">78.3</td><td align="center">86.4</td><td align="center">80.7</td><td align="center">88.5</td><td align="center">92.0</td></tr>
    <tr><td>AIME26</td><td align="center">72.8</td><td align="center">89.6</td><td align="center">91.4</td><td align="center"><b>93.4</b></td><td align="center">80.9</td><td align="center">86.5</td><td align="center">82.3</td><td align="center">87.0</td><td align="center">92.1</td></tr>
    <tr><td>IMO-AnswerBench (olympiad math)</td><td align="center">59.2</td><td align="center">76.6</td><td align="center">81.4</td><td align="center"><b>82.8</b></td><td align="center">65.5</td><td align="center">70.7</td><td align="center">65.6</td><td align="center">76.0</td><td align="center">80.4</td></tr>
    <tr><td rowspan="3">Coding</td><td>SciCode</td><td align="center">20.3</td><td align="center">32.4</td><td align="center">35.2</td><td align="center">35.2</td><td align="center">25.8</td><td align="center">28.2</td><td align="center">37.9</td><td align="center"><b>40.3</b></td><td align="center">37.2</td></tr>
    <tr><td>LiveCodeBench v6</td><td align="center">57.8</td><td align="center">72.8</td><td align="center">76.0</td><td align="center">77.4</td><td align="center">56.7</td><td align="center">66.5</td><td align="center">76.2</td><td align="center"><b>79.9</b></td><td align="center">79.3</td></tr>
    <tr><td>SWE-bench Verified</td><td align="center">47.1</td><td align="center">61.5</td><td align="center">64.1</td><td align="center">65.5</td><td align="center">54.7</td><td align="center">61.0</td><td align="center">47.3</td><td align="center">57.5</td><td align="center"><b>69.9</b></td></tr>
    <tr><td rowspan="1">Instruction following</td><td>IFBench</td><td align="center">67.0</td><td align="center">72.7</td><td align="center">75.3</td><td align="center">76.0</td><td align="center">53.8</td><td align="center">58.9</td><td align="center">73.4</td><td align="center"><b>77.9</b></td><td align="center">57.4</td></tr>
    <tr><td rowspan="1">Long context</td><td>AA-LCR</td><td align="center">57.0</td><td align="center">69.2</td><td align="center">72.2</td><td align="center"><b>73.0</b></td><td align="center">64.7</td><td align="center">68.4</td><td align="center">58.9</td><td align="center">64.6</td><td align="center">68.5</td></tr>
  </tbody>
</table>

</details>

<div align="center">
  <em>Accuracy numbers measured by NVIDIA under a consistent harness (NeMo Gym / NeMo Evaluator SDK); each setting is a single run. Bold marks the best score in each row.</em>
</div>

<div align="center">
  <img src="./dory_tokens_reasoning.png" alt="Output token reduction from looping" width="600">
  <br>
  <em>Additional loops improve reasoning accuracy while reducing output length. Compared with one loop, Dory2.0 generates 34%, 42% and 44% fewer output tokens at two, three and four loops, averaged over all benchmarks, with reductions of about 50% on math and agentic tasks.</em>
</div>

<div align="center">
  <img src="./dory_cost_per_solved_task.png" alt="Cost per solved task relative to K=1" width="600">
  <br>
  <em>Shorter outputs and higher task completion rates can offset the additional computation from looping. Cost per solved task combines output length, decode throughput and solve rate, relative to one loop. Values below 1.0× indicate a lower cost. At two loops, Dory2.0 lowers the cost per solved task on 10 of 13 benchmarks, by more than half on SciCode, GDPval and Terminal-Bench 2.1. At four loops, it is lower on six benchmarks.</em>
</div>

<div align="center">
  <img src="./dory_lastloop_kv_cache.png" alt="Last-loop KV caching at four loops" width="600">
  <br>
  <em>Last-loop KV caching keeps attention KV memory at the one-loop footprint, regardless of loop count, with no retraining. By comparison, default per-loop caching uses 2.5× as much attention KV memory at four loops as at one loop. At K=4, last-loop caching retains most of the accuracy gains from looping.</em>
</div>

## **Quick Start Guide**

The model can be served with vLLM (an open-source inference engine) or llama.cpp.

### **vLLM**

**Note:** Dory2.0 support in vLLM is under review in [vllm-project/vllm#69214](https://github.com/vllm-project/vllm/pull/69214). Until it is included in a vLLM release, install vLLM from [`dory2-rebase-20261103`](https://github.com/fladhak/vllm/tree/dory2-rebase-20261103). It adds the Dory2.0 model, per-request loop counts, last-loop KV caching, and self-speculative decoding (`loop_draft`) with prefix caching.

```shell
VLLM_USE_PRECOMPILED=1 \
VLLM_PRECOMPILED_WHEEL_COMMIT=0b5a44fe08c86883a71223ec2920865ca5c1a227 \
pip install "git+https://github.com/fladhak/vllm.git@dory2-rebase-20261103"
```

`VLLM_USE_PRECOMPILED=1` reuses the prebuilt vLLM kernels of the upstream commit the branch is based on (`0b5a44fe08`), avoiding local CUDA compilation.

#### **Launch The Server**

```shell
vllm serve nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16 \
    --dtype bfloat16 \
    --max-model-len 262144 \
    --hf-overrides '{"n_recurrent_loops": 4, "recurrent_kv_cache_mode": "per_loop"}' \
    --speculative-config '{"method": "loop_draft", "num_speculative_tokens": 3, "draft_loops": 1}' \
    --enable-prefix-caching \
    --attention-config '{"backend": "FLASH_ATTN"}' \
    --reasoning-parser nemotron_v3 \
    --tool-call-parser qwen3_coder \
    --enable-auto-tool-choice
```

**Validated context:** 256K tokens. Lower `--max-model-len` if you are memory-constrained or want more KV-cache headroom at higher concurrency.

#### **Choosing The Loop Count**

We recommend **two loops** as the default starting point for a good balance between accuracy and compute. Most of the accuracy gain from looping comes from the second loop, with smaller gains beyond that (see the [benchmarks](#benchmarks)).

Use **one loop** when minimizing compute per token is the priority. Consider **four loops** when additional accuracy matters more, particularly for agentic tasks such as Terminal-Bench and SWE-bench. Because higher loop counts can also reduce the number of generated tokens, evaluate the end-to-end latency and cost on your workload when choosing a setting.

To use a different loop count, update `n_recurrent_loops` in `--hf-overrides` in the command above.

#### **Reducing The KV Cache Memory Overhead**

By default, each loop keeps its own attention KV cache, so KV cache memory grows with the loop count. **Last-loop KV caching** instead keeps a single cache per recurrent attention layer where each loop overwrites the previous loop's entries, so the cache holds only the final loop's keys and values. This keeps the KV cache footprint at the one-loop size for any loop count, leaving more capacity for longer contexts or concurrent requests.

To enable it, set `recurrent_kv_cache_mode` to `"last_loop"`. In our experiments, the accuracy with last-loop caching stays close to the per-loop mode with nearly unchanged output lengths (see the figure above).

#### **Self-Speculative Decoding**

The same checkpoint drafts tokens at a lower loop count and verifies them at the request's loop count in a single pass, so no separate draft model is needed. The command above enables it with `--speculative-config '{"method": "loop_draft", "num_speculative_tokens": 3, "draft_loops": 1}'`; `draft_loops` must be below `n_recurrent_loops`. Remove `--speculative-config` to serve without speculation.

Self-speculative decoding works with both `per_loop` and `last_loop` KV caching. With speculative decoding, prefix caching is off unless `--enable-prefix-caching` is passed, as in the command above. Prefix-cache entries are kept separate per loop count.

### **llama.cpp**

**Note:** Dory2.0 support in llama.cpp is available in [ggml-org/llama.cpp#32766](https://github.com/ggml-org/llama.cpp/pull/32766). Until it is included in a llama.cpp release, build from the Dory2.0 enabled source below. These examples use the `nemotron-academia` branch and pin revision `c7a2009584dce855eb7dece379010e89f1ceb521`.

#### **Build On Apple Silicon**

These commands target **native ARM64 macOS on Apple Silicon**. Install [Homebrew](https://brew.sh/) and Apple's Command Line Tools (`xcode-select --install`) first.

```shell
brew install cmake openssl@3

git clone --branch nemotron-academia https://github.com/shan18/llama.cpp.git llama.cpp-dory
cd llama.cpp-dory
git checkout --detach c7a2009584dce855eb7dece379010e89f1ceb521

HF_UI_VERSION=b12110 cmake -S . -B build \
    -DCMAKE_BUILD_TYPE=Release \
    -DCMAKE_OSX_ARCHITECTURES=arm64 \
    -DCMAKE_OSX_SYSROOT="$(xcrun --show-sdk-path)" \
    -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON \
    -DGGML_BLAS=ON -DGGML_BLAS_VENDOR=Apple \
    -DLLAMA_BUILD_SERVER=ON \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_APP=OFF \
    -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=ON \
    -DLLAMA_OPENSSL=ON -DOPENSSL_ROOT_DIR="$(brew --prefix openssl@3)"
cmake --build build --target llama-server --parallel

./build/bin/llama-server --list-devices
```

The build uses Metal and a prebuilt browser UI. Confirm that `--list-devices` reports the Apple GPU before launching the server. No Python environment or JavaScript build is required to run the server.

#### **Build On Linux with CUDA**

These commands require Linux with a supported NVIDIA GPU and driver, the CUDA toolkit, a C/C++ compiler, CMake, and Git. Run them from the directory that will contain `llama.cpp-dory/`:

```shell
git clone --branch nemotron-academia https://github.com/shan18/llama.cpp.git llama.cpp-dory
cd llama.cpp-dory
git checkout --detach c7a2009584dce855eb7dece379010e89f1ceb521

HF_UI_VERSION=b12110 cmake -S . -B build-cuda \
    -DCMAKE_BUILD_TYPE=Release \
    -DGGML_CUDA=ON -DGGML_CUDA_GRAPHS=ON \
    -DGGML_NATIVE=OFF \
    -DLLAMA_BUILD_SERVER=ON \
    -DLLAMA_BUILD_TESTS=OFF -DLLAMA_BUILD_EXAMPLES=OFF -DLLAMA_BUILD_APP=OFF \
    -DLLAMA_BUILD_UI=OFF -DLLAMA_USE_PREBUILT_UI=ON
cmake --build build-cuda --target llama-server --parallel

./build-cuda/bin/llama-server --list-devices
```

For NVIDIA GB300, add `-DCMAKE_CUDA_ARCHITECTURES=103` to the CMake command. For another NVIDIA GPU, set the option to its CUDA compute capability or omit it for native detection. Confirm that `--list-devices` reports the NVIDIA GPU before launching the server.

#### **Download The GGUF Checkpoint**

Download the [`NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16.gguf`](https://huggingface.co/nvidia/NVIDIA-Nemotron-Labs-Dory2.0-4B-GGUF) checkpoint and place it in `llama.cpp-dory/`.

#### **Launch The Server**

##### **Apple Silicon**

From `llama.cpp-dory/`, start a local server with two loops and reasoning enabled:

```shell
./build/bin/llama-server \
    -m ./NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16.gguf \
    --alias dory \
    --host 127.0.0.1 --port 8080 \
    -ngl 999 \
    --ctx-size 4096 --parallel 1 \
    --batch-size 512 --ubatch-size 512 \
    --cache-type-k f16 --cache-type-v f16 \
    --flash-attn on \
    --no-context-shift \
    --jinja --reasoning on \
    --temp 1.0 --top-p 0.95 --top-k 0 --min-p 0 --repeat-penalty 1 \
    --override-kv "dory2.num_loops=int:2,dory2.recurrent_kv_cache_mode=str:per_loop"
```

##### **Linux With CUDA**

From `llama.cpp-dory/`, start a local CUDA server with two loops and reasoning enabled:

```shell
export LD_LIBRARY_PATH="$PWD/build-cuda/bin${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

./build-cuda/bin/llama-server \
    -m ./NVIDIA-Nemotron-Labs-Dory2.0-4B-BF16.gguf \
    --alias dory \
    --host 127.0.0.1 --port 8080 \
    -ngl 999 \
    --ctx-size 32768 --parallel 1 \
    --batch-size 512 --ubatch-size 512 \
    --cache-type-k f16 --cache-type-v f16 \
    --flash-attn on \
    --no-context-shift \
    --jinja --reasoning on \
    --temp 1.0 --top-p 0.95 --top-k 0 --min-p 0 --repeat-penalty 1 \
    --override-kv "dory2.num_loops=int:2,dory2.recurrent_kv_cache_mode=str:per_loop"
```

Keep `-ngl 999` to request GPU offload for all model layers. Verify GPU detection and layer offload in the startup logs.

Once the server is ready, open **http://127.0.0.1:8080** on the same machine for the chat interface. The server is local-only and unauthenticated. Its OpenAI-compatible API is at **http://127.0.0.1:8080/v1**, with model identifier `dory` from `--alias`. Use the [API client examples](#api-client) below to prompt the model programmatically.
