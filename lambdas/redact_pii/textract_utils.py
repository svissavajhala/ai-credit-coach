import boto3
from typing import Dict, Any, List
import time
from botocore.exceptions import ClientError

class TextractUtils:
    def __init__(self):
        self.textract = boto3.client('textract')
        
    def extract_text_from_pdf(self, bucket: str, key: str) -> str:
        """
        Extract text from PDF using Amazon Textract
        Uses async API for PDFs (required for multi-page documents)
        """
        try:
            # Start async job
            response = self.textract.start_document_text_detection(
                DocumentLocation={
                    'S3Object': {
                        'Bucket': bucket,
                        'Name': key
                    }
                }
            )
            job_id = response['JobId']
            
            # Wait for job completion
            status = 'IN_PROGRESS'
            while status == 'IN_PROGRESS':
                response = self.textract.get_document_text_detection(JobId=job_id)
                status = response['JobStatus']
                if status == 'FAILED':
                    raise Exception(f"Textract job failed: {response.get('StatusMessage')}")
                if status == 'IN_PROGRESS':
                    time.sleep(1)
            
            # Collect all pages
            pages: List[str] = []
            next_token = None
            
            while True:
                if next_token:
                    response = self.textract.get_document_text_detection(
                        JobId=job_id,
                        NextToken=next_token
                    )
                else:
                    response = self.textract.get_document_text_detection(JobId=job_id)
                
                # Extract text from each block
                for block in response['Blocks']:
                    if block['BlockType'] == 'LINE':
                        pages.append(block['Text'])
                
                next_token = response.get('NextToken')
                if not next_token:
                    break
            
            # Join all text with newlines
            return '\n'.join(pages)
            
        except ClientError as e:
            raise Exception(f"Error processing PDF: {str(e)}")
        
    def validate_extraction(self, text: str) -> bool:
        """
        Basic validation of extracted text
        """
        if not text or len(text.strip()) < 10:
            return False
        return True