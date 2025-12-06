"""
AI Model Wrapper for Groq LLM
Provides a clean interface to interact with Groq's Llama model.
"""

from groq import Groq
import config
import json
from typing import List, Dict, Any, Generator


class GroqModel:
    """Wrapper class for Groq API interactions"""
    
    def __init__(self, api_key: str = None, model: str = "llama-3.3-70b-versatile"):
        """
        Initialize Groq client
        
        Args:
            api_key: Groq API key (defaults to config.groq_api)
            model: Model name to use
        """
        self.api_key = api_key or config.groq_api
        self.model = model
        # Initialize Groq client
        try:
            self.client = Groq(api_key=self.api_key)
        except TypeError as e:
            # If there's a proxy issue with older version, try creating custom http client
            if 'proxies' in str(e):
                try:
                    import httpx
                    http_client = httpx.Client()
                    self.client = Groq(api_key=self.api_key, http_client=http_client)
                except:
                    # Fall back to basic initialization
                    import os
                    os.environ.pop('HTTP_PROXY', None)
                    os.environ.pop('HTTPS_PROXY', None)
                    os.environ.pop('http_proxy', None)
                    os.environ.pop('https_proxy', None)
                    self.client = Groq(api_key=self.api_key)
            else:
                raise
    
    def chat_completion(
        self, 
        messages: List[Dict[str, str]], 
        temperature: float = 0.7,
        max_tokens: int = 2048,
        stream: bool = False,
        tools: List[Dict[str, Any]] = None
    ) -> Any:
        """
        Generate a chat completion
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            temperature: Sampling temperature (0-2)
            max_tokens: Maximum tokens to generate
            stream: Whether to stream the response
            tools: Optional list of tool definitions for function calling
            
        Returns:
            Completion response or generator if streaming
        """
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_completion_tokens": max_tokens,
            "stream": stream
        }
        
        # Add tools if provided (for function calling)
        if tools:
            params["tools"] = tools
            params["tool_choice"] = "auto"
        
        completion = self.client.chat.completions.create(**params)
        
        if stream:
            return completion
        else:
            return completion.choices[0].message
    
    def chat_completion_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> Generator[str, None, None]:
        """
        Generate streaming chat completion
        
        Args:
            messages: List of message dicts
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Yields:
            Content chunks as strings
        """
        completion = self.chat_completion(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            stream=True
        )
        
        for chunk in completion:
            content = chunk.choices[0].delta.content
            if content:
                yield content
    
    def simple_query(self, prompt: str, system_prompt: str = None) -> str:
        """
        Simple query interface for single prompts
        
        Args:
            prompt: User prompt
            system_prompt: Optional system prompt
            
        Returns:
            Model response as string
        """
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = self.chat_completion(messages=messages, stream=False)
        return response.content


# Global model instance
_model_instance = None

def get_model():
    """Get or create the global Groq model instance"""
    global _model_instance
    if _model_instance is None:
        _model_instance = GroqModel()
    return _model_instance


# Convenience functions
def chat(messages: List[Dict[str, str]], **kwargs) -> str:
    """Quick chat completion"""
    model = get_model()
    response = model.chat_completion(messages=messages, stream=False, **kwargs)
    return response.content


def query(prompt: str, system_prompt: str = None) -> str:
    """Quick single query"""
    model = get_model()
    return model.simple_query(prompt, system_prompt)
