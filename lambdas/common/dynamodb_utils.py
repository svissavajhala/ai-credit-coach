import boto3
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import json
from .logging_utils import PIISafeLogger
from .security_utils import SecurityUtils

logger = PIISafeLogger(__name__)

class DynamoDBUtils:
    def __init__(self, table_name: str):
        self.dynamodb = boto3.resource('dynamodb')
        self.table = self.dynamodb.Table(table_name)
        self.security = SecurityUtils()
        
    def store_redacted_text(
        self, 
        analysis_job_id: str, 
        user_id: str, 
        redacted_text: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        Store redacted text with TTL and optional metadata
        """
        try:
            ttl = self.security.calculate_ttl(hours=24)
            
            item = {
                'PK': f'REDACTED#{analysis_job_id}',
                'SK': f'USER#{user_id}',
                'type': 'redacted_text',
                'content': redacted_text,
                'ttl': ttl,
                'created_at': datetime.now().isoformat()
            }
            
            if metadata:
                item['metadata'] = metadata
                
            self.table.put_item(Item=item)
            
        except Exception as e:
            logger.error(f"Error storing redacted text: {str(e)}")
            raise
            
    def get_redacted_text(self, analysis_job_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve redacted text and metadata by job ID and user ID
        """
        try:
            response = self.table.get_item(
                Key={
                    'PK': f'REDACTED#{analysis_job_id}',
                    'SK': f'USER#{user_id}'
                }
            )
            
            if 'Item' not in response:
                return None
                
            item = response['Item']
            return {
                'content': item.get('content'),
                'metadata': item.get('metadata'),
                'created_at': item.get('created_at')
            }
            
        except Exception as e:
            logger.error(f"Error retrieving redacted text: {str(e)}")
            raise
            
    def store_analysis_result(
        self, 
        analysis_job_id: str, 
        user_id: str, 
        analysis_result: Dict[str, Any]
    ) -> None:
        """
        Store analysis result with TTL (7 days)
        """
        try:
            ttl = self.security.calculate_ttl(hours=24 * 7)  # 7 days
            
            item = {
                'PK': f'ANALYSIS#{analysis_job_id}',
                'SK': f'USER#{user_id}',
                'type': 'analysis_result',
                'content': analysis_result,
                'ttl': ttl,
                'created_at': datetime.now().isoformat(),
                'expires_at': datetime.fromtimestamp(ttl).isoformat()
            }
            
            self.table.put_item(Item=item)
            
        except Exception as e:
            logger.error(f"Error storing analysis result: {str(e)}")
            raise
            
    def get_analysis_result(self, analysis_job_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve analysis result by job ID and user ID
        """
        try:
            response = self.table.get_item(
                Key={
                    'PK': f'ANALYSIS#{analysis_job_id}',
                    'SK': f'USER#{user_id}'
                }
            )
            
            if 'Item' not in response:
                return None
                
            item = response['Item']
            # Check if item is expired (backup to DynamoDB TTL)
            if 'ttl' in item and item['ttl'] < datetime.now().timestamp():
                self.delete_analysis_result(analysis_job_id, user_id)
                return None
                
            return {
                'content': item.get('content'),
                'created_at': item.get('created_at'),
                'expires_at': item.get('expires_at')
            }
            
        except Exception as e:
            logger.error(f"Error retrieving analysis result: {str(e)}")
            raise
            
    def delete_redacted_text(self, analysis_job_id: str, user_id: str) -> None:
        """
        Manually delete redacted text (for cleanup)
        """
        try:
            self.table.delete_item(
                Key={
                    'PK': f'REDACTED#{analysis_job_id}',
                    'SK': f'USER#{user_id}'
                }
            )
        except Exception as e:
            logger.error(f"Error deleting redacted text: {str(e)}")
            raise
            
    def delete_analysis_result(self, analysis_job_id: str, user_id: str) -> None:
        """
        Manually delete analysis result
        """
        try:
            self.table.delete_item(
                Key={
                    'PK': f'ANALYSIS#{analysis_job_id}',
                    'SK': f'USER#{user_id}'
                }
            )
        except Exception as e:
            logger.error(f"Error deleting analysis result: {str(e)}")
            raise