#!/usr/bin/env bash

# ===== MinerU 服务启动脚本 =====

# 1. 激活 conda 环境

conda activate mineru

# 2. 进入 vLLM 部署目录
cd /data_extend/qjk_workspace/thu_graduation_project/vllm_deploy || exit 1

# 3. 设置 GPU
export CUDA_VISIBLE_DEVICES=4

mineru-openai-server \
  --engine vllm \
  --model MinerU2.5-2509-1.2B \
  --host 0.0.0.0 \
  --port 30000 \
  --gpu-memory-utilization 0.85 \
  --tensor-parallel-size 1