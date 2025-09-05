import os
import boto3
import json
from typing import Dict, Any, Optional
from datetime import datetime
import time
from botocore.exceptions import ClientError
import re
from functools import wraps
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('api_client')

def retry_with_backoff(max_retries=3, base_delay=1):
    """Retry decorator with exponential backoff"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = base_delay
            last_exception = None
            
            for retry in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except ClientError as e:
                    error_code = e.response['Error']['Code']
                    if error_code in ['ThrottlingException', 'TooManyRequestsException']:
                        if retry == max_retries - 1:
                            raise
                        time.sleep(delay)
                        delay *= 2
                        last_exception = e
                        continue
                    raise
                except Exception as e:
                    if retry == max_retries - 1:
                        raise
                    time.sleep(delay)
                    delay *= 2
                    last_exception = e
                    
            raise last_exception
        return wrapper
    return decorator

class APIClient:
    def __init__(self, mock: bool = False):
        """Initialize API client with optional mock mode"""
        self.mock = mock
        if not mock:
            try:
                self.s3 = boto3.client('s3')
                self.lambda_client = boto3.client('lambda')
                self.bucket_name = os.getenv('S3_BUCKET_NAME')
                
                if not self.bucket_name:
                    raise ValueError("S3_BUCKET_NAME environment variable not set")
                    
                # Test AWS credentials
                self.s3.list_buckets()
                
            except Exception as e:
                logger.error(f"Failed to initialize API client: {str(e)}")
                raise

    def _validate_user_id(self, user_id: str) -> bool:
        """Validate user ID format"""
        return bool(re.match(r'^[a-zA-Z0-9-]{4,36}$', user_id))
    
    def _validate_job_id(self, job_id: str) -> bool:
        """Validate job ID format"""
        return bool(re.match(r'^[a-zA-Z0-9-]{36}$', job_id))
    
    @retry_with_backoff()
    def upload_statement(self, file_data: bytes, user_id: str) -> Dict[str, Any]:
        """
        Upload statement and start analysis
        Returns job_id for tracking
        """
        if self.mock:
            return self._mock_upload_response()
            
        if not self._validate_user_id(user_id):
            raise ValueError("Invalid user ID format")
            
        try:
            # Generate safe file key
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            file_key = f"{user_id}/{timestamp}.pdf"
            
            # Upload to S3
            self.s3.put_object(
                Bucket=self.bucket_name,
                Key=file_key,
                Body=file_data,
                ContentType='application/pdf'
            )
            
            # Invoke redaction Lambda
            response = self.lambda_client.invoke(
                FunctionName=os.getenv('REDACT_LAMBDA_NAME'),
                InvocationType='RequestResponse',
                Payload=json.dumps({
                    'Records': [{
                        's3': {
                            'bucket': {'name': self.bucket_name},
                            'object': {'key': file_key}
                        }
                    }]
                })
            )
            
            result = json.loads(response['Payload'].read())
            
            if result.get('statusCode', 500) != 200:
                raise Exception(result.get('body', {}).get('message', 'Unknown error'))
            
            return {
                'job_id': result['body']['analysis_job_id'],
                'status': 'processing'
            }
            
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == 'NoSuchBucket':
                raise Exception("Storage configuration error")
            elif error_code == 'AccessDenied':
                raise Exception("Access denied to storage")
            raise Exception(f"Upload failed: {str(e)}")
            
        except Exception as e:
            logger.error(f"Failed to upload statement: {str(e)}")
            raise
            
    def get_analysis_status(self, job_id: str, user_id: str) -> Dict[str, Any]:
        """Check analysis job status"""
        if self.mock:
            return self._mock_analysis_status()
            
        try:
            response = self.lambda_client.invoke(
                FunctionName=os.getenv('STATUS_LAMBDA_NAME'),
                Payload=json.dumps({
                    'analysis_job_id': job_id,
                    'user_id': user_id
                })
            )
            
            return json.loads(response['Payload'].read())
            
        except Exception as e:
            raise Exception(f"Failed to get analysis status: {str(e)}")
            
    def get_analysis_results(self, job_id: str, user_id: str) -> Dict[str, Any]:
        """Get analysis results once complete"""
        if self.mock:
            return self._mock_analysis_results()
            
        try:
            response = self.lambda_client.invoke(
                FunctionName=os.getenv('RESULTS_LAMBDA_NAME'),
                Payload=json.dumps({
                    'analysis_job_id': job_id,
                    'user_id': user_id
                })
            )
            
            return json.loads(response['Payload'].read())
            
        except Exception as e:
            raise Exception(f"Failed to get analysis results: {str(e)}")
            
    def ask_question(self, job_id: str, user_id: str, question: str) -> Dict[str, Any]:
        """Send question to Q&A endpoint"""
        if self.mock:
            return self._mock_qa_response(question)
            
        try:
            response = self.lambda_client.invoke(
                FunctionName=os.getenv('QA_LAMBDA_NAME'),
                Payload=json.dumps({
                    'analysis_job_id': job_id,
                    'user_id': user_id,
                    'question': question
                })
            )
            
            return json.loads(response['Payload'].read())
            
        except Exception as e:
            raise Exception(f"Failed to get Q&A response: {str(e)}")
            
    def _mock_upload_response(self) -> Dict[str, Any]:
        """Mock response for testing"""
        return {
            'job_id': 'mock-job-123',
            'status': 'processing'
        }
        
    def _mock_analysis_status(self) -> Dict[str, Any]:
        """Mock status response"""
        return {
            'status': 'completed',
            'message': 'Analysis complete'
        }
        
    def _mock_analysis_results(self) -> Dict[str, Any]:
        """Mock analysis results"""
        return {
            'narrative': 'Your statement shows a total spend of $2,450 this month.',
            'insights': [
                {
                    'category': 'Unusual Spend',
                    'description': 'Large transaction of $500 at Electronics Store',
                    'impact': 8
                },
                {
                    'category': 'Fees',
                    'description': 'Late payment fee of $35 charged',
                    'impact': 7
                }
            ],
            'actions': [
                {
                    'action': 'Pay $150 extra this month',
                    'benefit': 'Avoid $25 in interest charges',
                    'savings': 25
                }
            ],
            'spending_categories': {
                'Shopping': 500,
                'Dining': 300,
                'Groceries': 400,
                'Entertainment': 250,
                'Bills & Utilities': 1000
            },
            'citations': [
                {
                    'source': 'Card Terms',
                    'text': 'Late payments incur a fee of $35',
                    'relevance': 0.95
                }
            ]
        }
        
    def _mock_qa_response(self, question: str) -> Dict[str, Any]:
        """Mock Q&A response"""
        return {
            'answer': f'Based on your statement, here is my response to: {question}',
            'citations': [
                {
                    'source': 'Card Terms',
                    'text': 'Relevant policy information...',
                    'relevance': 0.9
                }
            ]
        }