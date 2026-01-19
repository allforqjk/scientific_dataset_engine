import requests
import json
from typing import List, Dict, Optional, Iterator
from src.utils.llmUtils import calculate_max_output_tokens


class QwenClient:
    def __init__(self, base_url: str = "http://localhost:30010", model_name: str = "Qwen3-4B-Instruct-2507"):
        """
        初始化 Qwen3 客户端

        :param base_url: vLLM 服务的基础 URL（不含 /v1/...）
        :param model_name: 模型名称（通常为 'qwen3'，主要用于兼容性）
        """
        self.base_url = base_url.rstrip('/')
        self.model_name = model_name
        self.chat_endpoint = f"{self.base_url}/v1/chat/completions"

    def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        top_p: float = 0.8,
        top_k: int = 20,
        max_tokens: int = 1024,
        stream: bool = False,
        timeout: int = 60
    ) -> str | Iterator[str]:
        """
        发送聊天请求

        :param messages: 对话历史，格式如 [{"role": "user", "content": "..."}, ...]
        :param temperature: 采样温度
        :param top_p: 核采样概率
        :param top_k: 仅考虑 top-k 个 token
        :param max_tokens: 最大生成长度
        :param stream: 是否启用流式输出
        :param timeout: 请求超时时间（秒）
        :return: 如果 stream=False，返回完整字符串；否则返回生成器（逐字输出）
        """
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": temperature,
            "top_p": top_p,
            "top_k": top_k,
            "max_tokens": max_tokens,
            "stream": stream
        }

        headers = {"Content-Type": "application/json"}

        if not stream:
            response = requests.post(
                self.chat_endpoint,
                headers=headers,
                json=payload,
                timeout=timeout
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
        else:
            # 流式响应
            return self._stream_chat(payload, headers, timeout)

    def _stream_chat(
        self,
        payload: dict,
        headers: dict,
        timeout: int
    ) -> Iterator[str]:
        """内部方法：处理流式响应"""
        with requests.post(
            self.chat_endpoint,
            headers=headers,
            json=payload,
            stream=True,
            timeout=timeout
        ) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if line:
                    decoded = line.decode('utf-8')
                    if decoded.startswith("data: "):
                        data_str = decoded[6:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            delta = chunk["choices"][0]["delta"]
                            content = delta.get("content", "")
                            if content:
                                yield content
                        except Exception as e:
                            # 可选：记录日志或忽略
                            continue

    def simple_chat(
        self,
        user_message: str,
        system_prompt: Optional[str] = None,
        **kwargs
    ) -> str | Iterator[str]:
        """
        快捷方法：单轮对话（自动构造 messages）

        :param user_message: 用户输入
        :param system_prompt: 系统提示（可选）
        :param kwargs: 其他参数（如 temperature, stream 等）
        :return: 模型回复
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": user_message})
        # 设置最大的输出长度
        if 'max_tokens' not in kwargs:
            kwargs['max_tokens'] = calculate_max_output_tokens(
                user_message, system_prompt)
        return self.chat(messages, **kwargs)
