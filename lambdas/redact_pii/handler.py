import json
import uuid
import boto3
from datetime import datetime
from typing import Dict, Any

from .textract_utils import TextractUtils
from .comprehend_utils import ComprehendUtils
from ..common.dynamodb_utils import DynamoDBUtils
from ..common.logging_utils import PIISafeLogger
from ..common.config import Config
from ..common.response_utils import ResponseUtils

logger = PIISafeLogger(__name__)

def handler(event, context):
    """
    Lambda handler for the PII redaction pipeline
    """
    try:
        # Initialize utilities
        textract = TextractUtils()
        comprehend = ComprehendUtils()
        config = Config()
        dynamodb = DynamoDBUtils(config.DYNAMODB_TABLE)
        
        # Extract S3 details from event
        record = event['Records'][0]
        bucket = record['s3']['bucket']['name']
        key = record['s3']['object']['key']
        user_id = key.split('/')[0]  # Assuming key format: user_id/filename.pdf
        
        # Generate unique job ID
        analysis_job_id = str(uuid.uuid4())
        
        # Extract text from PDF
        raw_text = textract.extract_text_from_pdf(bucket, key)
        if not textract.validate_extraction(raw_text):
            return ResponseUtils.validation_error("Text extraction failed validation")
            
        # Enhanced PII detection and redaction
        redacted_text, detected_entities = comprehend.detect_and_redact(raw_text)
        
        # Store metadata about detected PII (for auditing)
        pii_metadata = {
            'entity_count': len(detected_entities),
            'entity_types': list(set(e['Type'] for e in detected_entities)),
            'timestamp': datetime.now().isoformat(),
            'document_key': key
        }
        
        # Store redacted text with TTL and metadata
        dynamodb.store_redacted_text(
            analysis_job_id=analysis_job_id,
            user_id=user_id,
            redacted_text=redacted_text,
            metadata=pii_metadata
        )
        
        # Invoke analysis Lambda asynchronously
        lambda_client = boto3.client('lambda')
        lambda_client.invoke(
            FunctionName='analyze_statement',
            InvocationType='Event',
            Payload=json.dumps({
                'analysis_job_id': analysis_job_id,
                'user_id': user_id
            })
        )
        
        return ResponseUtils.success_response(
            message='Statement processing started',
            data={
                'analysis_job_id': analysis_job_id,
                'pii_stats': {
                    'entities_found': len(detected_entities),
                    'entity_types': list(set(e['Type'] for e in detected_entities))
                }
            }
        )
        
    except Exception as e:
        logger.error(f"Error processing statement: {str(e)}")
        return ResponseUtils.error_response(str(e))