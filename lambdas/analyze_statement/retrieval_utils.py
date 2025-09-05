import boto3
from typing import List, Dict, Any
import json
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

class RetrievalUtils:
    def __init__(self, opensearch_domain: str):
        """Initialize with OpenSearch domain endpoint"""
        self.opensearch = boto3.client('opensearch')
        self.bedrock = boto3.client('bedrock-runtime')
        self.domain = opensearch_domain
        
    @retry_with_backoff()
    def fetch_relevant_kb(self, query: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """
        Fetch relevant KB documents using semantic search
        Returns list of {source, text, relevance} dictionaries
        """
        try:
            # Generate query embedding using Bedrock
            query_vector = self._generate_embedding(query)
            
            # OpenSearch kNN query with pre and post filtering
            search_query = {
                "size": top_k * 2,  # Fetch more for post-filtering
                "query": {
                    "bool": {
                        "must": [
                            {
                                "knn": {
                                    "embedding_vector": {
                                        "vector": query_vector,
                                        "k": top_k * 2
                                    }
                                }
                            }
                        ],
                        "filter": [
                            # Filter for active/valid KB entries
                            {"term": {"status": "active"}},
                            {"range": {"valid_until": {"gte": "now"}}}
                        ]
                    }
                },
                "_source": ["content", "source", "type", "last_updated"]
            }
            
            # Call OpenSearch
            response = self.opensearch.search(
                DomainName=self.domain,
                Index='knowledge-base',
                Body=json.dumps(search_query)
            )
            
            # Process and filter results
            hits = response['hits']['hits']
            results = []
            
            for hit in hits:
                source = hit['_source']
                
                # Calculate semantic similarity score
                similarity = self._calculate_similarity(
                    query_vector,
                    source.get('embedding_vector', [])
                )
                
                # Only include if similarity is above threshold
                if similarity > 0.7:  # Configurable threshold
                    results.append({
                        'source': source.get('source', 'Unknown'),
                        'text': source.get('content', ''),
                        'relevance': similarity,
                        'type': source.get('type', 'general'),
                        'last_updated': source.get('last_updated')
                    })
            
            # Sort by relevance and take top_k
            results.sort(key=lambda x: x['relevance'], reverse=True)
            return results[:top_k]
            
        except Exception as e:
            logger.error(f"Error retrieving KB content: {str(e)}")
            # Return empty list on error, don't fail the whole analysis
            return []
            
    @retry_with_backoff()
    def _generate_embedding(self, text: str) -> List[float]:
        """
        Generate embeddings using Amazon Bedrock
        Uses Titan Embeddings model
        """
        try:
            response = self.bedrock.invoke_model(
                modelId='amazon.titan-embed-text-v1',
                body=json.dumps({
                    'inputText': text[:8000]  # Limit text length
                })
            )
            
            response_body = json.loads(response['body'].read())
            return response_body['embedding']
            
        except Exception as e:
            logger.error(f"Error generating embedding: {str(e)}")
            raise
            
    def _calculate_similarity(self, vec1: List[float], vec2: List[float]) -> float:
        """
        Calculate cosine similarity between two vectors
        """
        if not vec1 or not vec2 or len(vec1) != len(vec2):
            return 0.0
            
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        norm1 = sum(a * a for a in vec1) ** 0.5
        norm2 = sum(b * b for b in vec2) ** 0.5
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
            
        return dot_product / (norm1 * norm2)
        
    def format_kb_context(self, kb_results: List[Dict[str, Any]]) -> str:
        """
        Format KB results into prompt context
        Organizes by type and relevance
        """
        if not kb_results:
            return ""
            
        # Group by type
        grouped_results = {}
        for result in kb_results:
            kb_type = result['type']
            if kb_type not in grouped_results:
                grouped_results[kb_type] = []
            grouped_results[kb_type].append(result)
        
        # Format each group
        context_parts = []
        for kb_type, results in grouped_results.items():
            context_parts.append(f"\n=== {kb_type.upper()} Knowledge ===\n")
            
            # Sort by relevance within each group
            results.sort(key=lambda x: x['relevance'], reverse=True)
            
            for result in results:
                context_parts.append(
                    f"Source: {result['source']}\n"
                    f"Relevance: {result['relevance']:.2f}\n"
                    f"Last Updated: {result['last_updated']}\n"
                    f"Content: {result['text']}\n"
                )
            
        return "\n---\n".join(context_parts)