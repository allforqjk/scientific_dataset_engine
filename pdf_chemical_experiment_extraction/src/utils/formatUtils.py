import json
import re

# 一个更健壮的 JSON 解析函数，处理非标准转义字符
def safe_json_loads(s: str):
    # 先尝试直接解析
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass

    # 将所有 \x（x 不是标准转义字符）替换为 \\x
    def escape_backslash(match):
        char = match.group(1)
        if char in '"\\/bfnrtu':
            return match.group(0)  # 保留合法转义
        else:
            return '\\\\' + char   # 把 \x → \\x

    fixed = re.sub(r'\\(.)', escape_backslash, s)
    return json.loads(fixed)
