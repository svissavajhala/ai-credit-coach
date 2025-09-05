import os
from typing import Dict, Any

class Config:
    # DynamoDB Settings
    DYNAMODB_TABLE = os.environ.get('DYNAMODB_TABLE', 'ai-credit-coach')
    
    # Bedrock Settings
    BEDROCK_MODEL_ID = os.environ.get('BEDROCK_MODEL_ID', 'anthropic.claude-3-sonnet-20240229-v1:0')
    MAX_TOKENS = 4096
    TEMPERATURE = 0.7
    
    # Security Settings
    PII_RETENTION_HOURS = 24  # TTL for redacted text
    ANALYSIS_RETENTION_DAYS = 7  # TTL for analysis results
    
    # Response Schema
    ANALYSIS_SCHEMA = {
        "type": "object",
        "required": ["narrative", "insights", "actions", "citations"],
        "properties": {
            "narrative": {
                "type": "string",
                "description": "Plain language summary of the statement"
            },
            "insights": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["category", "description"],
                    "properties": {
                        "category": {"type": "string"},
                        "description": {"type": "string"},
                        "impact": {"type": "number"}
                    }
                }
            },
            "actions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["action", "benefit"],
                    "properties": {
                        "action": {"type": "string"},
                        "benefit": {"type": "string"},
                        "savings": {"type": "number"}
                    }
                }
            },
            "citations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["source", "text"],
                    "properties": {
                        "source": {"type": "string"},
                        "text": {"type": "string"},
                        "relevance": {"type": "number"}
                    }
                }
            }
        }
    }
    
    # Bedrock Prompt Template
    ANALYSIS_PROMPT_TEMPLATE = """
    Analyze this credit card statement and provide insights. Focus on:
    1. Unusual spending patterns or potential fraud
    2. Hidden fees and charges
    3. Interest calculations and minimum payment impact
    4. Spending categories and trends
    5. Recurring subscriptions
    6. Rewards and APR rules

    Statement Text:
    {redacted_text}

    Knowledge Base Context:
    {kb_context}

    Provide analysis in this exact JSON format:
    {schema}
    """