"""Question loader for loading questions from JSON files."""

import json
import os
from typing import Dict, List, Optional
from pathlib import Path


class QuestionLoader:
    """Loads and manages interview questions from JSON files."""
    
    def __init__(self, config_dir: str = "config"):
        """Initialize the question loader.
        
        Args:
            config_dir: Directory containing question JSON files
        """
        self.config_dir = Path(config_dir)
        self.questions_by_area: Dict[str, List[Dict]] = {}
        self.area_metadata: Dict[str, Dict] = {}
        
    def load_area(self, area: str) -> bool:
        """Load questions for a specific area.
        
        Args:
            area: The area name (e.g., 'ai' for ai.json)
            
        Returns:
            True if loaded successfully, False otherwise
        """
        try:
            file_path = self.config_dir / f"{area.lower()}.json"
            
            if not file_path.exists():
                return False
                
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                
            self.questions_by_area[area.upper()] = data.get('questions', [])
            self.area_metadata[area.upper()] = {
                'description': data.get('description', ''),
                'area': data.get('area', area.upper())
            }
            
            return True
            
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading questions for {area}: {e}")
            return False
    
    def get_questions(self, area: str) -> List[Dict]:
        """Get all questions for an area.
        
        Args:
            area: The area name
            
        Returns:
            List of question dictionaries
        """
        # Try to load if not already loaded
        if area.upper() not in self.questions_by_area:
            self.load_area(area)
            
        return self.questions_by_area.get(area.upper(), [])
    
    def get_question_by_id(self, area: str, question_id: str) -> Optional[Dict]:
        """Get a specific question by ID.
        
        Args:
            area: The area name
            question_id: The question ID
            
        Returns:
            Question dictionary or None if not found
        """
        questions = self.get_questions(area)
        for q in questions:
            if q.get('id') == question_id:
                return q
        return None
    
    def get_questions_by_category(self, area: str, category: str) -> List[Dict]:
        """Get questions filtered by category.
        
        Args:
            area: The area name
            category: The category to filter by
            
        Returns:
            List of question dictionaries
        """
        questions = self.get_questions(area)
        return [q for q in questions if q.get('category') == category]
    
    def get_questions_by_difficulty(self, area: str, difficulty: str) -> List[Dict]:
        """Get questions filtered by difficulty.
        
        Args:
            area: The area name
            difficulty: The difficulty level
            
        Returns:
            List of question dictionaries
        """
        questions = self.get_questions(area)
        return [q for q in questions if q.get('difficulty') == difficulty]
    
    def get_available_areas(self) -> List[str]:
        """Get list of available interview areas.
        
        Returns:
            List of area names
        """
        areas = []
        for file_path in self.config_dir.glob("*.json"):
            if file_path.name != "agent_config.json":
                area = file_path.stem.upper()
                areas.append(area)
        return areas
    
    def load_agent_config(self) -> Dict:
        """Load agent configuration from agent_config.json.
        
        Returns:
            Dictionary containing agent configuration
        """
        try:
            config_path = self.config_dir / "agent_config.json"
            with open(config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading agent config: {e}")
            return {}