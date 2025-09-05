# AI Credit Coach UI

A Streamlit application that provides AI-powered analysis of credit card statements with secure PII redaction.

## Features

- **Secure Statement Upload**: PDF statements are processed with automatic PII redaction
- **Smart Analysis**: Get insights about spending patterns, fees, and potential savings
- **Interactive Charts**: Visual breakdown of spending by category
- **AI-Powered Q&A**: Ask questions about your statement and get contextual answers
- **Knowledge Base Integration**: Responses backed by card terms and financial knowledge

## Setup

1. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

2. Install dependencies:
```bash
pip install -r requirements.txt
```

3. Set up environment variables:
```bash
# Create .env file with:
S3_BUCKET_NAME=your-bucket-name
REDACT_LAMBDA_NAME=redact-pii-lambda
STATUS_LAMBDA_NAME=check-status-lambda
RESULTS_LAMBDA_NAME=get-results-lambda
QA_LAMBDA_NAME=qa-lambda
```

4. Run the application:
```bash
streamlit run app.py
```

## Development

- Set `mock=True` in APIClient initialization for testing without AWS backend
- Mock responses provide realistic test data
- All PII handling is done on the backend - UI never sees raw data

## Security Notes

- Never log or display raw statement content
- All PII redaction happens in AWS Lambda
- UI only receives and displays redacted content
- Chat history stored in session state only
- No persistent storage of sensitive data

## AWS Setup Required

1. S3 bucket for statement uploads
2. Lambda functions for:
   - PII redaction pipeline
   - Analysis status checks
   - Results retrieval
   - Q&A endpoint
3. IAM role with permissions for:
   - S3 uploads
   - Lambda invocation
   - Status checking

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## License

MIT License