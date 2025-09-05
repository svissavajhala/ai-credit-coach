import boto3
import json
from typing import Dict, Any
from jsonschema import validate
from ..common.config import Config
from ..common.logging_utils import PIISafeLogger
import time
from botocore.exceptions import ClientError
from functools import wraps

logger = PIISafeLogger(__name__)

def retry_with_backoff(max_retries=3, initial_delay=1):
    """Retry decorator with exponential backoff"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            for retry in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except ClientError as e:
                    if e.response['Error']['Code'] in ['ThrottlingException', 'TooManyRequestsException']:
                        if retry == max_retries - 1:
                            raise
                        logger.warning(f"Rate limited, retrying in {delay}s...")
                        time.sleep(delay)
                        delay *= 2
                    else:
                        raise
            return func(*args, **kwargs)
        return wrapper
    return decorator

class BedrockUtils:
    def __init__(self):
        self.bedrock = boto3.client('bedrock-runtime')
        self.config = Config()
    
    @retry_with_backoff()
    def analyze_statement(self, redacted_text: str, kb_context: str) -> Dict[str, Any]:
        """
        Analyze credit card statement using Bedrock
        With retry logic for rate limits and timeouts
        """
        prompt = self.config.ANALYSIS_PROMPT_TEMPLATE.format(
            redacted_text=redacted_text,
            kb_context=kb_context,
            schema=json.dumps(self.config.ANALYSIS_SCHEMA, indent=2)
        )
        
        try:
            response = self.bedrock.invoke_model_with_response_stream(
                modelId=self.config.BEDROCK_MODEL_ID,
                body=json.dumps({
                    "prompt": prompt,
                    "max_tokens": self.config.MAX_TOKENS,
                    "temperature": self.config.TEMPERATURE,
                    "response_format": {"type": "json_object"}
                })
            )
            
            # Handle streaming response
            response_body = ""
            for event in response.get('body'):
                if 'chunk' in event:
                    chunk = json.loads(event['chunk']['bytes'])
                    response_body += chunk.get('completion', '')
            
            analysis = json.loads(response_body)
            
            # Validate response against schema
            try:
                validate(instance=analysis, schema=self.config.ANALYSIS_SCHEMA)
            except Exception as e:
                raise ValueError(f"Invalid analysis format: {str(e)}")
                
            return analysis
            
        except ClientError as e:
            if e.response['Error']['Code'] == 'ModelStreamErrorException':
                logger.error("Model stream error, falling back to sync invocation")
                return self._fallback_sync_invoke(prompt)
            raise
            
    def _fallback_sync_invoke(self, prompt: str) -> Dict[str, Any]:
        """Fallback to synchronous invocation if streaming fails"""
        response = self.bedrock.invoke_model(
            modelId=self.config.BEDROCK_MODEL_ID,
            body=json.dumps({
                "prompt": prompt,
                "max_tokens": self.config.MAX_TOKENS,
                "temperature": self.config.TEMPERATURE,
                "response_format": {"type": "json_object"}
            })
        )
        
        response_body = json.loads(response['body'].read())
        return json.loads(response_body['completion'])
        
    def extract_key_metrics(self, analysis: Dict[str, Any]) -> Dict[str, Any]:
        """
        Extract key metrics from analysis for quick access
        """
        metrics = {
            'total_potential_savings': sum(
                action.get('savings', 0) 
                for action in analysis['actions'] 
                if 'savings' in action
            ),
            'high_impact_insights': [
                insight['description'] 
                for insight in analysis['insights'] 
                if insight.get('impact', 0) > 7
            ],
            'citation_count': len(analysis['citations']),
            'action_count': len(analysis['actions']),
            'insight_count': len(analysis['insights'])
        }
        
        # Add average impact score
        impacts = [
            insight.get('impact', 0) 
            for insight in analysis['insights'] 
            if 'impact' in insight
        ]
        metrics['average_impact'] = sum(impacts) / len(impacts) if impacts else 0
        
        return metrics