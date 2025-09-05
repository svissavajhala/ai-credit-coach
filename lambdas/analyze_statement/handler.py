import json
import os
from typing import Dict, Any
from datetime import datetime

from .bedrock_utils import BedrockUtils
from .schema_validator import SchemaValidator
from .retrieval_utils import RetrievalUtils
from ..common.dynamodb_utils import DynamoDBUtils
from ..common.logging_utils import PIISafeLogger
from ..common.config import Config
from ..common.response_utils import ResponseUtils

logger = PIISafeLogger(__name__)

def handler(event, context):
    """
    Lambda handler for the statement analysis pipeline
    """
    try:
        # Initialize utilities
        config = Config()
        bedrock = BedrockUtils()
        validator = SchemaValidator()
        dynamodb = DynamoDBUtils(config.DYNAMODB_TABLE)
        retrieval = RetrievalUtils(os.environ.get('OPENSEARCH_DOMAIN'))
        
        # Extract job details
        analysis_job_id = event.get('analysis_job_id')
        user_id = event.get('user_id')
        
        if not analysis_job_id or not user_id:
            return ResponseUtils.validation_error("Missing required parameters: analysis_job_id and user_id")
        
        # Fetch redacted text with metadata
        redacted_data = dynamodb.get_redacted_text(analysis_job_id, user_id)
        if not redacted_data:
            return ResponseUtils.not_found_error("Redacted text not found")
            
        redacted_text = redacted_data['content']
        pii_metadata = redacted_data.get('metadata', {})
        
        # Log processing start with safe metadata
        logger.info("Starting analysis", extra={
            'analysis_job_id': analysis_job_id,
            'entity_count': pii_metadata.get('entity_count', 0),
            'entity_types': pii_metadata.get('entity_types', [])
        })
        
        # Fetch relevant KB content
        kb_results = retrieval.fetch_relevant_kb(redacted_text)
        kb_context = retrieval.format_kb_context(kb_results)
        
        # Generate analysis using Bedrock
        analysis = bedrock.analyze_statement(redacted_text, kb_context)
        
        # Validate analysis
        validation_error = validator.validate_analysis(analysis)
        if validation_error:
            return ResponseUtils.validation_error(f"Analysis validation failed: {validation_error}")
            
        # Extract key metrics
        metrics = bedrock.extract_key_metrics(analysis)
        
        # Enhance analysis with metadata
        analysis.update({
            'metrics': metrics,
            'kb_sources': [
                {
                    'source': result['source'],
                    'relevance': result['relevance']
                }
                for result in kb_results
            ],
            'processing_metadata': {
                'processed_at': datetime.now().isoformat(),
                'pii_stats': {
                    'entities_found': pii_metadata.get('entity_count', 0),
                    'entity_types': pii_metadata.get('entity_types', [])
                }
            }
        })
        
        # Store analysis results
        dynamodb.store_analysis_result(
            analysis_job_id=analysis_job_id,
            user_id=user_id,
            analysis_result=analysis
        )
        
        # Clean up redacted text after successful analysis
        try:
            dynamodb.delete_redacted_text(analysis_job_id, user_id)
        except Exception as e:
            logger.warning(f"Failed to delete redacted text: {str(e)}")
        
        return ResponseUtils.success_response(
            message='Analysis completed successfully',
            data={
                'analysis_job_id': analysis_job_id,
                'metrics': metrics,
                'kb_sources': analysis['kb_sources'],
                'processing_metadata': analysis['processing_metadata']
            }
        )
        
    except Exception as e:
        logger.error(f"Error analyzing statement: {str(e)}")
        return ResponseUtils.error_response(str(e))