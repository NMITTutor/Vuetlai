"""
vueltai/llm.py
=========================================================
Unified LLM Client (Nova 2 Lite)
Production Mode: No Mocks. Real API Calls Only.
"""
import os
import json
import requests  # Ensure 'requests' is installed: pip install requests

class NovaClient:
    def __init__(self):
        # 1. Configuration
        self.api_key = os.getenv("NOVA_API_KEY")
        if not self.api_key:
            raise ValueError("CRITICAL: NOVA_API_KEY environment variable is not set.")
            
        self.endpoint = "https://api.nova-llm.com/v1/chat/completions" # Replace with exact Nova endpoint
        self.model = "nova-2-lite"

    def generate(self, system_prompt, user_prompt):
        """
        Executes a real inference call to the Nova 2 Lite API.
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            # Adjust these parameters based on Nova 2 Lite documentation
            "temperature": 0.3, 
            "max_tokens": 500
        }

        try:
            print(f"[-] LLM Request: Sending {len(user_prompt)} chars to {self.model}...")
            
            response = requests.post(self.endpoint, json=payload, headers=headers, timeout=30)
            response.raise_for_status() # Raises error for 4xx/5xx codes
            
            # Parsing logic (Standard OpenAI format assumed; adjust if Nova differs)
            result = response.json()
            content = result['choices'][0]['message']['content']
            
            return content

        except requests.exceptions.RequestException as e:
            # Return error string so the UI sees the failure instead of crashing silently
            return f"[LLM CONNECTION ERROR]: {str(e)}"
        except (KeyError, IndexError) as e:
            return f"[LLM PARSING ERROR]: Unexpected API response format. Raw: {response.text}"