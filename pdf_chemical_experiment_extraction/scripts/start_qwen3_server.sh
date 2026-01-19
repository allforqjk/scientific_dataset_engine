#!/usr/bin/env bash

# ===== vLLM Qwen3 服务启动脚本 =====

# 1. 激活 conda 环境
conda activate mineru

# 2. 进入 vLLM 部署目录
cd /data_extend/qjk_workspace/thu_graduation_project/vllm_deploy || exit 1

# 3. 设置 GPU（多卡）
# export CUDA_VISIBLE_DEVICES=0,1,2,3
export CUDA_VISIBLE_DEVICES=4,5,6,7

# 4. 启动 vLLM OpenAI Server
vllm serve Qwen3-4B-Instruct-2507 \
  --host 0.0.0.0 \
  --port 30010 \
  --tensor-parallel-size 4 \
  --limit-mm-per-prompt.video 0 \
  --async-scheduling \
  --gpu-memory-utilization 0.90 \
  --max-num-seqs 32 \
  --max-model-len 8192
