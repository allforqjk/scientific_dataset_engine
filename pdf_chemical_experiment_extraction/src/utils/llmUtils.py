from transformers import AutoTokenizer
from config.paths import TOKENIZER_PATH
from config.settings import MAX_CONTEXT_LENGTH
from typing import List, Dict, Optional, Iterator


tokenizer = AutoTokenizer.from_pretrained(
    TOKENIZER_PATH,
    trust_remote_code=True,
    local_files_only=True
)

# 计算文本的token数量


def count_text_token(text):
    token_count = len(tokenizer.encode(text))
    return token_count


# 计算最大能过输出的token设置
def calculate_max_output_tokens(user_message: str, system_prompt: Optional[str] = None,):
    user_message_tokens = count_text_token(user_message)
    system_prompt_tokens = count_text_token(
        system_prompt) if system_prompt else 0
    available_tokens = MAX_CONTEXT_LENGTH - \
        user_message_tokens - system_prompt_tokens - 300 # 预留300个token作为缓冲
    return max(0, available_tokens)
