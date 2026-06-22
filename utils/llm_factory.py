import dashscope
from config import settings
import time

def retry_api_call(func):
    def wrapper(*args, **kwargs):
        max_retries = 3
        for i in range(max_retries):
            try:
                return func(*args, **kwargs)
            except Exception as e:
                if i == max_retries - 1:
                    raise e
                print(f"API调用遇到网络或SSL错误: {e}，正在进行第 {i+1} 次重试...")
                time.sleep(3)
    return wrapper

class LLMFactory:
    def __init__(self):
        dashscope.api_key = settings.DASHSCOPE_API_KEY
    
    @retry_api_call
    def call_reasoning(self, prompt: str, system_prompt: str = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = dashscope.Generation.call(
            model=settings.MODEL_REASONING,
            messages=messages,
            result_format='message'
        )
        
        if response.status_code == 200:
            return response.output.choices[0].message.content
        else:
            raise Exception(f"LLM调用失败: {response}")
    
    @retry_api_call
    def call_writing(self, prompt: str, system_prompt: str = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = dashscope.Generation.call(
            model=settings.MODEL_WRITING,
            messages=messages,
            result_format='message'
        )
        
        if response.status_code == 200:
            return response.output.choices[0].message.content
        else:
            raise Exception(f"LLM调用失败: {response}")
    
    @retry_api_call
    def call_long_context(self, prompt: str, system_prompt: str = None) -> str:
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = dashscope.Generation.call(
            model=settings.MODEL_LONG_CONTEXT,
            messages=messages,
            result_format='message'
        )
        
        if response.status_code == 200:
            return response.output.choices[0].message.content
        else:
            raise Exception(f"LLM调用失败: {response}")
