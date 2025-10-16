"""Utility functions for the interviewer agent."""

import re
from typing import List


def clean_text(text: str) -> str:
    """Clean and normalize text.
    
    Args:
        text: Input text to clean
        
    Returns:
        Cleaned text
    """
    if not text:
        return ""
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def extract_keywords(text: str, keyword_list: List[str]) -> List[str]:
    """Extract keywords from text that match a provided list.
    
    Args:
        text: Text to search for keywords
        keyword_list: List of keywords to look for
        
    Returns:
        List of detected keywords
    """
    if not text or not keyword_list:
        return []
    
    text_lower = text.lower()
    detected = []
    
    for keyword in keyword_list:
        keyword_lower = keyword.lower()
        # Use word boundary matching for better accuracy
        pattern = r'\b' + re.escape(keyword_lower) + r'\b'
        if re.search(pattern, text_lower):
            detected.append(keyword)
    
    return detected


def contains_affirmation(text: str, affirmation_keywords: List[str]) -> bool:
    """Check if text contains affirmative keywords.
    
    Args:
        text: Text to check
        affirmation_keywords: List of keywords that indicate affirmation
        
    Returns:
        True if affirmation detected, False otherwise
    """
    if not text:
        return False
    
    text_lower = clean_text(text).lower()
    
    for keyword in affirmation_keywords:
        if keyword.lower() in text_lower:
            return True
    
    return False


def contains_negation(text: str, negation_keywords: List[str]) -> bool:
    """Check if text contains negative/rejection keywords.
    
    Args:
        text: Text to check
        negation_keywords: List of keywords that indicate negation
        
    Returns:
        True if negation detected, False otherwise
    """
    if not text:
        return False
    
    text_lower = clean_text(text).lower()
    
    for keyword in negation_keywords:
        if keyword.lower() in text_lower:
            return True
    
    return False


def format_summary(summary_data: dict) -> str:
    """Format interview summary data into a readable string.
    
    Args:
        summary_data: Dictionary containing summary information
        
    Returns:
        Formatted summary string
    """
    area = summary_data.get('area', 'Unknown')
    total = summary_data.get('total_questions', 0)
    categories = summary_data.get('categories_covered', [])
    
    summary = f"Interview Summary - {area}\n"
    summary += f"Total Questions: {total}\n"
    summary += f"Categories Covered: {', '.join(categories) if categories else 'None'}\n"
    
    return summary