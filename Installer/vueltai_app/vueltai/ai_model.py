"""
vueltai/ai_model.py
=============================================================================
Neural Interface: AiModel
-----------------------------------------------------------------------------
Wraps the raw Foundation Model (AWS Nova Lite).
Provides a standard 'invoke' method for Agents (Curator/Choreographer).

WARNING: Requires valid AWS Credentials configured in the environment.
=============================================================================
"""
import boto3
import os
from botocore.exceptions import ClientError

class AiModel:
    """
    The Intelligence Layer.
    Connects to Amazon Nova Lite via AWS Bedrock.
    """
    def __init__(self):
        # Ensure region is set, default to us-east-1 if not provided
        self.region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
        
        try:
            self.client = boto3.client("bedrock-runtime", region_name=self.region)
        except Exception as e:
            raise RuntimeError(f"AiModel Init Failed: {e}. Check your AWS credentials.")

        # Target: Amazon Nova Lite (v1)
        # Note: Ensure you have model access enabled in Bedrock console
        self.model_id = os.getenv("AWS_BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")

    def invoke(self, system_instruction: str, user_prompt: str) -> str:
        """
        Sends a prompt to the model and returns the text response.
        Uses the Bedrock Converse API standard.
        """
        messages = [{
            "role": "user", 
            "content": [{"text": user_prompt}]
        }]
        
        system = [{"text": system_instruction}]
        
        # Inference Parameters optimized for Nova Lite
        inference_config = {
            "maxTokens": 2000,
            "temperature": 0.3,
            "topP": 0.9
        }

        try:
            response = self.client.converse(
                modelId=self.model_id,
                messages=messages,
                system=system,
                inferenceConfig=inference_config
            )
            
            # Extract content from Converse API response structure
            output_content = response['output']['message']['content'][0]['text']
            return output_content.strip()

        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_msg = e.response['Error']['Message']
            return f"[AiModel Error]: {error_code} - {error_msg}"
            
        except Exception as e:
            return f"[System Error]: {str(e)}"
