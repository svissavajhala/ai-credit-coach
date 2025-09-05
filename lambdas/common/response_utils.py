import json
from typing import Dict, Any, Optional

class ResponseUtils:
    @staticmethod
    def success_response(message: str, data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Create a standardized success response
        """
        response = {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'success': True,
                'message': message,
                **(data or {})
            })
        }
        return response

    @staticmethod
    def error_response(message: str, status_code: int = 500, error_type: str = 'InternalServerError') -> Dict[str, Any]:
        """
        Create a standardized error response
        """
        response = {
            'statusCode': status_code,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'success': False,
                'error': {
                    'type': error_type,
                    'message': message
                }
            })
        }
        return response

    @staticmethod
    def validation_error(message: str) -> Dict[str, Any]:
        """
        Create a validation error response
        """
        return ResponseUtils.error_response(
            message=message,
            status_code=400,
            error_type='ValidationError'
        )

    @staticmethod
    def not_found_error(message: str) -> Dict[str, Any]:
        """
        Create a not found error response
        """
        return ResponseUtils.error_response(
            message=message,
            status_code=404,
            error_type='NotFoundError'
        )

    @staticmethod
    def security_error(message: str) -> Dict[str, Any]:
        """
        Create a security error response
        """
        return ResponseUtils.error_response(
            message=message,
            status_code=403,
            error_type='SecurityError'
        )