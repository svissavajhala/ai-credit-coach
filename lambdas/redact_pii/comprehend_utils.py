import boto3
from typing import Dict, Any, List, Tuple
import re
from ..common.logging_utils import PIISafeLogger
from botocore.exceptions import ClientError
from functools import wraps
import time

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

class ComprehendUtils:
    def __init__(self):
        self.comprehend = boto3.client('comprehend')
        self.custom_patterns = {
            'CREDIT_CARD': r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b',
            'CVV': r'\b\d{3,4}\b(?=.*(?:CVV|CVC|security code))',
            'EXPIRY_DATE': r'\b(0[1-9]|1[0-2])/([0-9]{2}|[0-9]{4})\b',
            'ACCOUNT_NUMBER': r'\b\d{8,12}\b(?=.*(?:account|acct))',
            'ROUTING_NUMBER': r'\b\d{9}\b(?=.*(?:routing|rtn))',
            'BALANCE': r'\$?\s*\d+(?:,\d{3})*\.?\d*\b(?=.*(?:balance|bal))',
            'TRANSACTION': r'\$?\s*\d+(?:,\d{3})*\.?\d*\b(?=.*(?:transaction|payment|charge))'
        }
        
    @retry_with_backoff()
    def detect_and_redact(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        """
        Comprehensive PII detection and redaction using both Comprehend
        and custom patterns for financial data
        """
        # First pass: AWS Comprehend PII detection
        detected_entities = self._detect_pii_entities(text)
        redacted_text = self._apply_redactions(text, detected_entities)
        
        # Second pass: Custom pattern detection
        custom_entities = self._detect_custom_patterns(redacted_text)
        final_redacted_text = self._apply_redactions(redacted_text, custom_entities)
        
        # Third pass: Contextual redaction for financial data
        financial_entities = self._detect_financial_data(final_redacted_text)
        final_redacted_text = self._apply_redactions(final_redacted_text, financial_entities)
        
        # Combine all detected entities
        all_entities = detected_entities + custom_entities + financial_entities
        
        # Final validation
        if not self._validate_redaction(final_redacted_text):
            logger.warning("Potential PII remains after redaction")
            final_redacted_text = self._apply_aggressive_redaction(final_redacted_text)
        
        return final_redacted_text, all_entities
    
    @retry_with_backoff()
    def _detect_pii_entities(self, text: str) -> List[Dict[str, Any]]:
        """Detect PII using Amazon Comprehend with retry logic"""
        try:
            response = self.comprehend.detect_pii_entities(
                Text=text,
                LanguageCode='en'
            )
            return sorted(response['Entities'], key=lambda x: x['BeginOffset'], reverse=True)
        except Exception as e:
            logger.error(f"Error in Comprehend PII detection: {str(e)}")
            raise
    
    def _detect_custom_patterns(self, text: str) -> List[Dict[str, Any]]:
        """Detect financial and credit card related patterns"""
        entities = []
        for entity_type, pattern in self.custom_patterns.items():
            for match in re.finditer(pattern, text):
                entities.append({
                    'Type': entity_type,
                    'BeginOffset': match.start(),
                    'EndOffset': match.end(),
                    'Score': 1.0,
                    'Custom': True
                })
        return sorted(entities, key=lambda x: x['BeginOffset'], reverse=True)
    
    def _detect_financial_data(self, text: str) -> List[Dict[str, Any]]:
        """Detect contextual financial data patterns"""
        financial_patterns = {
            'PAYMENT_AMOUNT': r'\$?\s*\d+(?:,\d{3})*\.?\d*\s*(?=(?:payment|paid|due))',
            'CREDIT_LIMIT': r'\$?\s*\d+(?:,\d{3})*\.?\d*\s*(?=(?:limit|credit limit|available credit))',
            'INTEREST_RATE': r'\d+\.?\d*%\s*(?=(?:APR|interest|rate))',
            'REWARD_POINTS': r'\d+(?:,\d{3})*\s*(?=(?:points|miles|rewards))'
        }
        
        entities = []
        for entity_type, pattern in financial_patterns.items():
            for match in re.finditer(pattern, text):
                entities.append({
                    'Type': entity_type,
                    'BeginOffset': match.start(),
                    'EndOffset': match.end(),
                    'Score': 1.0,
                    'Custom': True
                })
        return sorted(entities, key=lambda x: x['BeginOffset'], reverse=True)
    
    def _apply_redactions(self, text: str, entities: List[Dict[str, Any]]) -> str:
        """Apply redactions with specific placeholders"""
        redacted = text
        for entity in entities:
            begin = entity['BeginOffset']
            end = entity['EndOffset']
            entity_type = entity['Type']
            
            placeholder = self._get_placeholder(entity_type)
            redacted = redacted[:begin] + placeholder + redacted[end:]
        
        return redacted
    
    def _get_placeholder(self, entity_type: str) -> str:
        """Get context-appropriate placeholder text"""
        placeholders = {
            'NAME': '[PERSON_NAME]',
            'ADDRESS': '[ADDRESS]',
            'CREDIT_CARD': '[CARD_NUMBER]',
            'CVV': '[CVV]',
            'EXPIRY_DATE': '[EXPIRY]',
            'PHONE': '[PHONE]',
            'EMAIL': '[EMAIL]',
            'SSN': '[SSN]',
            'BANK_ACCOUNT_NUMBER': '[ACCOUNT_NUMBER]',
            'PAYMENT_AMOUNT': '[AMOUNT]',
            'CREDIT_LIMIT': '[LIMIT]',
            'INTEREST_RATE': '[RATE]',
            'REWARD_POINTS': '[POINTS]',
            'BALANCE': '[BALANCE]',
            'TRANSACTION': '[TRANSACTION_AMOUNT]'
        }
        return placeholders.get(entity_type, f'[{entity_type}]')
    
    def _validate_redaction(self, text: str) -> bool:
        """Validate thorough PII removal"""
        validation_patterns = [
            r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b',  # Phone numbers
            r'\b\d{3}[-.]?\d{2}[-.]?\d{4}\b',   # SSN
            r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',  # Email
            r'\b\d{16}\b',  # Credit card numbers
            r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b',  # Credit card with separators
            r'\$?\s*\d+(?:,\d{3})*\.?\d*\b(?=.*(?:balance|payment|due))',  # Money amounts
            *self.custom_patterns.values()
        ]
        
        for pattern in validation_patterns:
            if re.search(pattern, text):
                return False
        return True
    
    def _apply_aggressive_redaction(self, text: str) -> str:
        """Apply aggressive redaction for maximum security"""
        # Redact all numbers of sufficient length
        text = re.sub(r'\b\d{4,}\b', '[REDACTED_NUMBER]', text)
        
        # Redact email-like patterns
        text = re.sub(r'\S+@\S+\.\S+', '[REDACTED_EMAIL]', text)
        
        # Redact potential names (words starting with capital letters)
        text = re.sub(r'\b[A-Z][a-z]{2,}\b', '[REDACTED_NAME]', text)
        
        # Redact currency amounts
        text = re.sub(r'\$\s*\d+(?:,\d{3})*\.?\d*', '[REDACTED_AMOUNT]', text)
        
        # Redact dates
        text = re.sub(r'\b\d{1,2}/\d{1,2}/\d{2,4}\b', '[REDACTED_DATE]', text)
        
        return text