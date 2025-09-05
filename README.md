# AI Credit Coach

An intelligent application that analyzes credit card statements to provide personalized financial insights and recommendations.

## Features

- Secure PII detection and redaction
- Intelligent statement analysis using Amazon Bedrock (Claude 3)
- Personalized financial insights and recommendations
- Knowledge base integration for context-aware advice
- Auto-cleanup of sensitive data
- Structured response format

## Architecture

The application consists of two main components:

1. **UI Application**
   - Web interface for statement uploads and analysis viewing
   - Secure file handling
   - Real-time analysis updates

2. **Serverless Backend**
   - Document Processing (AWS Lambda)
     - Text extraction (Amazon Textract)
     - PII redaction (Amazon Comprehend)
   - Analysis Pipeline (AWS Lambda)
     - Statement analysis (Amazon Bedrock)
     - Knowledge base integration (Amazon OpenSearch)
   - Secure data storage (Amazon DynamoDB)

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
cd ai-credit-coach-ui
pip install -r requirements.txt
```

2. Configure AWS credentials with access to:
   - AWS Lambda
   - Amazon Textract
   - Amazon Comprehend
   - Amazon Bedrock
   - Amazon DynamoDB
   - Amazon OpenSearch

3. Set up environment variables (create a .env file)

## Security

- All PII is automatically detected and redacted
- Data is encrypted at rest and in transit
- Automatic cleanup of sensitive data using TTL
- Secure logging practices

## Development

The project follows a modular architecture with clear separation of concerns:
- `lambdas/`: AWS Lambda functions
- `ai-credit-coach-ui/`: Web interface
- Common utilities in shared modules

## License

This project is licensed under the MIT License - see the LICENSE file for details