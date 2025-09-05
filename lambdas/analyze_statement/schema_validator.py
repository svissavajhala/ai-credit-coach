from jsonschema import validate, ValidationError
from typing import Dict, Any, Optional
from ..common.config import Config
from ..common.logging_utils import PIISafeLogger

logger = PIISafeLogger(__name__)

class SchemaValidator:
    def __init__(self):
        self.config = Config()
        
    def validate_analysis(self, analysis: Dict[str, Any]) -> Optional[str]:
        """
        Validate analysis response against schema
        Returns error message if invalid, None if valid
        """
        try:
            validate(instance=analysis, schema=self.config.ANALYSIS_SCHEMA)
            return self._validate_business_rules(analysis)
        except ValidationError as e:
            error_msg = f"Schema validation failed: {str(e)}"
            logger.error(error_msg)
            return error_msg
            
    def _validate_business_rules(self, analysis: Dict[str, Any]) -> Optional[str]:
        """
        Additional business rule validation beyond JSON schema
        """
        errors = []
        
        # Validate narrative length
        if len(analysis['narrative']) < 50:
            errors.append("Narrative too short (min 50 chars)")
            
        # Validate insights
        if len(analysis['insights']) < 1:
            errors.append("Must provide at least one insight")
        
        # Validate actions
        if len(analysis['actions']) < 1:
            errors.append("Must provide at least one action")
            
        # Validate citations
        if len(analysis['citations']) < 1:
            errors.append("Must provide at least one citation")
            
        # Check for reasonable numbers
        for action in analysis['actions']:
            if 'savings' in action and (action['savings'] < 0 or action['savings'] > 10000):
                errors.append("Action savings must be between 0 and 10000")
                
        for insight in analysis['insights']:
            if 'impact' in insight and (insight['impact'] < 0 or insight['impact'] > 10):
                errors.append("Insight impact must be between 0 and 10")
                
        return "; ".join(errors) if errors else None