"""Interview flow manager for dynamic question selection."""

import random
from typing import Dict, List, Optional
from src.memory_manager import MemoryManager
from src.question_loader import QuestionLoader
from src.utils import extract_keywords


class InterviewFlow:
    """Manages the dynamic flow of the interview."""
    
    def __init__(
        self,
        question_loader: QuestionLoader,
        memory_manager: MemoryManager,
        min_questions: int = 5,
        max_questions: int = 10
    ):
        """Initialize the interview flow manager.
        
        Args:
            question_loader: QuestionLoader instance
            memory_manager: MemoryManager instance
            min_questions: Minimum number of questions to ask
            max_questions: Maximum number of questions to ask
        """
        self.question_loader = question_loader
        self.memory = memory_manager
        self.min_questions = min_questions
        self.max_questions = max_questions
        
    def select_next_question(self) -> Optional[Dict]:
        """Select the next question to ask based on interview history.
        
        Returns:
            Question dictionary or None if no more questions
        """
        if not self.memory.area_of_interest:
            return None
        
        # Get all available questions for the area
        all_questions = self.question_loader.get_questions(self.memory.area_of_interest)
        
        if not all_questions:
            return None
        
        # Filter out already asked questions
        asked_ids = self.memory.get_asked_question_ids()
        available = [q for q in all_questions if q['id'] not in asked_ids]
        
        if not available:
            return None
        
        # Check if we should end the interview
        total_asked = self.memory.get_total_questions()
        if total_asked >= self.max_questions:
            return None
        
        # Select question based on context
        selected = self._select_contextual_question(available)
        
        return selected
    
    def _select_contextual_question(self, available_questions: List[Dict]) -> Optional[Dict]:
        """Select a question based on interview context and history.
        
        Args:
            available_questions: List of questions not yet asked
            
        Returns:
            Selected question or None
        """
        # If first question, prefer a basic one
        if self.memory.get_total_questions() == 0:
            return self._select_by_difficulty(available_questions, 'basic')
        
        # Get keywords from last answer
        last_keywords = self.memory.get_last_answer_keywords()
        
        # Try to find a question with follow-up triggers matching detected keywords
        if last_keywords:
            contextual = self._find_contextual_match(available_questions, last_keywords)
            if contextual:
                return contextual
        
        # Try to diversify categories
        covered_categories = self.memory.get_categories_covered()
        uncovered = [q for q in available_questions if q.get('category') not in covered_categories]
        
        if uncovered:
            return random.choice(uncovered)
        
        # Balance difficulty progression
        total_asked = self.memory.get_total_questions()
        
        if total_asked < 3:
            # Early questions: basic to intermediate
            preferred = self._select_by_difficulty(available_questions, ['basic', 'intermediate'])
        elif total_asked < 6:
            # Mid questions: intermediate to advanced
            preferred = self._select_by_difficulty(available_questions, ['intermediate', 'advanced', 'practical'])
        else:
            # Later questions: any difficulty
            preferred = random.choice(available_questions)
        
        return preferred if preferred else random.choice(available_questions)
    
    def _find_contextual_match(
        self,
        questions: List[Dict],
        keywords: List[str]
    ) -> Optional[Dict]:
        """Find questions with follow-up triggers matching keywords.
        
        Args:
            questions: Available questions
            keywords: Keywords detected in last answer
            
        Returns:
            Matching question or None
        """
        matches = []
        
        for question in questions:
            triggers = question.get('follow_up_triggers', [])
            # Check if any trigger matches any keyword
            for trigger in triggers:
                if any(trigger.lower() in kw.lower() or kw.lower() in trigger.lower() 
                       for kw in keywords):
                    matches.append(question)
                    break
        
        return random.choice(matches) if matches else None
    
    def _select_by_difficulty(
        self,
        questions: List[Dict],
        difficulty: str | List[str]
    ) -> Optional[Dict]:
        """Select a question by difficulty level.
        
        Args:
            questions: Available questions
            difficulty: Difficulty level(s) to filter by
            
        Returns:
            Selected question or None
        """
        difficulties = [difficulty] if isinstance(difficulty, str) else difficulty
        
        filtered = [q for q in questions if q.get('difficulty') in difficulties]
        
        return random.choice(filtered) if filtered else None
    
    def should_continue_interview(self) -> bool:
        """Determine if interview should continue.
        
        Returns:
            True if interview should continue, False otherwise
        """
        total = self.memory.get_total_questions()
        
        # Must ask at least min_questions
        if total < self.min_questions:
            return True
        
        # Stop if reached max_questions
        if total >= self.max_questions:
            return False
        
        # Check if there are more available questions
        if self.memory.area_of_interest:
            all_questions = self.question_loader.get_questions(self.memory.area_of_interest)
            asked_ids = self.memory.get_asked_question_ids()
            available = [q for q in all_questions if q['id'] not in asked_ids]
            
            return len(available) > 0
        
        return False
    
    def process_answer(self, answer: str, question: Dict) -> List[str]:
        """Process an answer and extract relevant keywords.
        
        Args:
            answer: The candidate's answer
            question: The question that was answered
            
        Returns:
            List of detected keywords
        """
        triggers = question.get('follow_up_triggers', [])
        detected_keywords = extract_keywords(answer, triggers)
        
        return detected_keywords