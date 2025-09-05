import boto3
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any
import json

class SecurityUtils:
    def __init__(self):
        self.comprehend = boto3.client('comprehend')
        
    def detect_and_redact_pii(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Detect and redact PII entities using Amazon Comprehend
        Returns: (redacted_text, list of detected entities)
        """
        # Detect PII entities
        response = self.comprehend.detect_pii_entities(
            Text=text,
            LanguageCode='en'
        )
        
        # Sort entities in reverse order to replace from end to start
        entities = sorted(
            response['Entities'], 
            key=lambda x: x['BeginOffset'], 
            reverse=True
        )
        
        # Replace each entity with a placeholder
        redacted_text = text
        detected_entities = []
        for entity in entities:
            entity_type = entity['Type']
            begin = entity['BeginOffset']
            end = entity['EndOffset']
            placeholder = f"[{entity_type}]"
            
            redacted_text = (
                redacted_text[:begin] + 
                placeholder + 
                redacted_text[end:]
            )
            
            detected_entities.append({
                'type': entity_type,
                'score': entity['Score'],
                'begin': begin,
                'end': end
            })
            
        return redacted_text, detected_entities

    @staticmethod
    def calculate_ttl(hours: int = 24) -> int:
        """Calculate TTL timestamp for DynamoDB (24 hours by default)"""
        return int((datetime.now() + timedelta(hours=hours)).timestamp())

    @staticmethod
    def validate_redacted_content(text: str) -> bool:
        """
        Basic validation that content appears to be properly redacted
        Returns False if common PII patterns are found
        """
        import re
        pii_patterns = [
            r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',  # Phone numbers
            r'\b\d{3}[-.]?\d{2}[-.]?\d{4}\b',   # SSN
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',  # Email
            r'\b\d{16}\b',  # Credit card numbers
            r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b',  # Credit card with spaces/hyphens
        ]
        
        for pattern in pii_patterns:
            if re.search(pattern, text):
                return False
        return True