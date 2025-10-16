"""Memory manager for storing interview Q&A and state."""

from enum import Enum
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


class InterviewState(Enum):
    """Interview state machine states."""
    GREETING = "greeting"
    AREA_SELECTION = "area_selection"
    CONFIRMATION = "confirmation"
    INTERVIEWING = "interviewing"
    SUMMARY = "summary"
    COMPLETE = "complete"


@dataclass
class QuestionAnswer:
    """Stores a single Q&A pair with metadata."""
    question_id: str
    question_text: str
    answer: str
    category: str
    timestamp: datetime = field(default_factory=datetime.now)
    keywords_detected: List[str] = field(default_factory=list)


class MemoryManager:
    """Manages interview state and Q&A history."""
    
    def __init__(self):
        """Initialize the memory manager."""
        self.current_state = InterviewState.GREETING
        self.area_of_interest: Optional[str] = None
        self.interview_started: bool = False
        self.interview_completed: bool = False
        self.qa_history: List[QuestionAnswer] = []
        self.asked_question_ids: set = set()
        self.current_question_id: Optional[str] = None
        self.awaiting_area_selection: bool = True
        self.awaiting_confirmation: bool = False
        self.awaiting_answer: bool = False
        self.retry_count: int = 0
        self.max_retries: int = 3
        
    def set_area_of_interest(self, area: str) -> None:
        """Set the interview area of interest."""
        self.area_of_interest = area
        self.awaiting_area_selection = False
        self.awaiting_confirmation = True
        self.transition_to(InterviewState.CONFIRMATION)
        
    def confirm_start(self) -> None:
        """Confirm interview start."""
        self.awaiting_confirmation = False
        self.interview_started = True
        self.transition_to(InterviewState.INTERVIEWING)
        
    def add_question_answer(
        self,
        question_id: str,
        question_text: str,
        answer: str,
        category: str,
        keywords_detected: Optional[List[str]] = None
    ) -> None:
        """Store a Q&A pair."""
        qa = QuestionAnswer(
            question_id=question_id,
            question_text=question_text,
            answer=answer,
            category=category,
            keywords_detected=keywords_detected or []
        )
        self.qa_history.append(qa)
        self.asked_question_ids.add(question_id)
        self.current_question_id = None
        self.awaiting_answer = False
        
    def set_current_question(self, question_id: str) -> None:
        """Mark a question as currently being asked."""
        self.current_question_id = question_id
        self.awaiting_answer = True
        
    def get_asked_question_ids(self) -> set:
        """Get set of already asked question IDs."""
        return self.asked_question_ids.copy()
    
    def get_categories_covered(self) -> List[str]:
        """Get list of categories covered so far."""
        return list(set(qa.category for qa in self.qa_history))
    
    def get_all_keywords_detected(self) -> List[str]:
        """Get all keywords detected in answers so far."""
        keywords = []
        for qa in self.qa_history:
            keywords.extend(qa.keywords_detected)
        return keywords
    
    def get_last_answer_keywords(self) -> List[str]:
        """Get keywords from the most recent answer."""
        if self.qa_history:
            return self.qa_history[-1].keywords_detected
        return []
    
    def get_total_questions(self) -> int:
        """Get total number of questions asked."""
        return len(self.qa_history)
    
    def complete_interview(self) -> None:
        """Mark interview as completed."""
        self.interview_completed = True
        self.interview_started = False
        self.awaiting_answer = False
        self.transition_to(InterviewState.COMPLETE)
        
    def get_summary_data(self) -> Dict:
        """Get summary data for the interview."""
        return {
            "area": self.area_of_interest,
            "total_questions": len(self.qa_history),
            "categories_covered": self.get_categories_covered(),
            "qa_history": [
                {
                    "question": qa.question_text,
                    "answer": qa.answer,
                    "category": qa.category
                }
                for qa in self.qa_history
            ]
        }
    
    def reset(self) -> None:
        """Reset the memory manager to initial state."""
        self.__init__()
    
    def transition_to(self, new_state: InterviewState) -> None:
        """Transition to a new state."""
        self.current_state = new_state
        self.retry_count = 0
    
    def increment_retry(self) -> bool:
        """Increment retry count and return True if max retries exceeded."""
        self.retry_count += 1
        return self.retry_count >= self.max_retries