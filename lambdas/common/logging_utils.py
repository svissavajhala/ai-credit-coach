import json
import logging
from pythonjsonlogger import jsonlogger
from typing import Any, Dict

class PIISafeLogger:
    def __init__(self, name: str):
        self.logger = logging.getLogger(name)
        logHandler = logging.StreamHandler()
        formatter = jsonlogger.JsonFormatter(
            fmt='%(asctime)s %(name)s %(levelname)s %(message)s'
        )
        logHandler.setFormatter(formatter)
        self.logger.addHandler(logHandler)
        self.logger.setLevel(logging.INFO)

    def _safe_dict(self, obj: Dict[str, Any]) -> Dict[str, Any]:
        """Remove potential PII fields from dictionaries before logging"""
        sensitive_fields = {
            'account_number', 'card_number', 'ssn', 'name', 'address', 
            'phone', 'email', 'dob', 'ip_address'
        }
        return {
            k: '[REDACTED]' if k.lower() in sensitive_fields else v 
            for k, v in obj.items()
        }

    def info(self, message: str, extra: Dict[str, Any] = None):
        if extra:
            extra = self._safe_dict(extra)
        self.logger.info(message, extra=extra)

    def error(self, message: str, extra: Dict[str, Any] = None):
        if extra:
            extra = self._safe_dict(extra)
        self.logger.error(message, extra=extra)

    def warning(self, message: str, extra: Dict[str, Any] = None):
        if extra:
            extra = self._safe_dict(extra)
        self.logger.warning(message, extra=extra)