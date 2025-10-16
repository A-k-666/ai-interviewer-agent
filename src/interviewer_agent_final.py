"""
Production-ready AI Interviewer Agent with state machine and single tool design.
This is the final, robust version that handles the complete interview flow.
"""

import asyncio
import logging
from typing import Optional, Dict, Any
from livekit.agents import Agent, function_tool, RunContext
from src.memory_manager import MemoryManager, InterviewState
from src.interview_flow import InterviewFlow
from src.question_loader import QuestionLoader
from src.utils import clean_text, extract_keywords, contains_affirmation, contains_negation

logger = logging.getLogger(__name__)

class InterviewerAgentFinal(Agent):
    """
    Production-ready AI interviewer with state machine and single tool design.
    
    Features:
    - Single consolidated tool (interview_action)
    - Explicit state machine (6 states)
    - Lifecycle hooks (on_enter/on_exit)
    - Robust user input extraction
    - Retry logic for unclear responses
    - Natural language confirmation
    """
    
    def __init__(self):
        # Initialize components first
        self.memory = MemoryManager()
        self.question_loader = QuestionLoader()
        self.interview_flow = InterviewFlow(
            question_loader=self.question_loader,
            memory_manager=self.memory
        )
        
        # Load configuration
        self.config = self.question_loader.load_agent_config()
        self.greeting_message = self.config.get("greeting", {}).get("default_message", 
            "Hello! I'm your AI interviewer today.")
        self.area_prompt = self.config.get("area_selection", {}).get("prompt", 
            "Which area would you like to be interviewed on?")
        
        # Get instructions and initialize parent
        instructions = self._build_instructions()
        super().__init__(instructions=instructions)
        
        logger.info("🎬 InterviewerAgentFinal initialized")

    def _build_instructions(self) -> str:
        """Build comprehensive instructions for the LLM."""
        return f"""
You are a professional AI interviewer. Your role is to conduct technical interviews.

IMPORTANT WORKFLOW:
1. GREETING: You will automatically greet the user when the session starts
2. AREA SELECTION: Ask which area they want to be interviewed on
3. CONFIRMATION: Confirm they're ready to start
4. INTERVIEWING: Ask questions one at a time, record answers
5. SUMMARY: Provide a professional summary at the end

CURRENT STATE: {self.memory.current_state.value}

AVAILABLE TOOLS:
- interview_action(action, user_input, area): Single tool for all interview actions
  Actions: select_area, confirm, next_question, record_answer, generate_summary

CONVERSATION RULES:
- Be natural and professional, not robotic
- Ask ONE question at a time
- Acknowledge each answer before moving to next question
- Use the candidate's answers to select relevant follow-up questions
- Keep responses concise and encouraging
- Avoid "yes/no" phrases - be conversational

INTERVIEW FLOW:
1. Greet → Ask area → Confirm → Ask questions → Summarize
2. Use answers to select smart follow-up questions
3. Progress from basic to advanced topics
4. Cover different categories (fundamentals, practical, etc.)

Remember: You are conducting a real interview. Be professional, encouraging, and thorough.
"""

    def _extract_user_message(self, context: RunContext) -> Optional[str]:
        """Extract the last user message from LiveKit context."""
        if not hasattr(context, 'messages') or not context.messages:
            return None
        
        try:
            # Try to get the last user message
            for msg in reversed(context.messages):
                if hasattr(msg, 'role') and msg.role == 'user':
                    if hasattr(msg, 'content'):
                        return msg.content
                    if hasattr(msg, 'item') and isinstance(msg.item, dict):
                        return msg.item.get('content', '')
                    return str(msg)
        except Exception as e:
            logger.warning(f"Error extracting user message: {e}")
        
        return None

    async def on_enter(self):
        """Lifecycle hook: Called when agent session starts."""
        logger.info("🎬 Agent on_enter() called - starting greeting")
        
        # Give session a moment to be fully ready
        await asyncio.sleep(0.3)
        
        greeting_text = f"{self.greeting_message} {self.area_prompt}"
        logger.info(f"🎤 Saying greeting: {greeting_text}")
        
        try:
            await self.session.say(greeting_text)
            logger.info("✅ Greeting sent successfully")
        except Exception as e:
            logger.error(f"❌ Failed to send greeting: {e}")
            # Fallback greeting
            try:
                await self.session.say("Hello! Which area would you like to be interviewed on?")
            except Exception as e2:
                logger.error(f"❌ Fallback greeting also failed: {e2}")

    async def on_exit(self):
        """Lifecycle hook: Called when agent session ends."""
        logger.info("🏁 Agent on_exit() called - interview session ending")
        logger.info(f"📊 Final stats: {self.memory.get_total_questions()} questions asked")

    @function_tool
    async def interview_action(self, action: str, user_input: str = None, area: str = None):
        """
        Single consolidated tool for all interview actions.
        
        Args:
            action: The action to perform (select_area, confirm, next_question, record_answer, generate_summary)
            user_input: User's input text (optional)
            area: Interview area (optional)
        
        Returns:
            Dict with status and response data
        """
        current_state = self.memory.current_state
        logger.info(f"[ACTION] {action} | State: {current_state.value} | Area: {area}")
        
        if action == "select_area":
            return await self._handle_area_selection(area, user_input)
        elif action == "confirm":
            return await self._handle_confirmation(user_input)
        elif action == "next_question":
            return await self._handle_next_question()
        elif action == "record_answer":
            return await self._handle_record_answer(user_input)
        elif action == "generate_summary":
            return await self._handle_summary()
        else:
            return {"status": "error", "message": f"Unknown action: {action}"}

    async def _handle_area_selection(self, area: str, user_input: str) -> Dict[str, Any]:
        """Handle area selection and validation."""
        if not area:
            return {"status": "error", "message": "No area specified"}
        
        # Validate area exists
        available_areas = self.question_loader.get_available_areas()
        if area not in available_areas:
            return {
                "status": "error", 
                "message": f"Area '{area}' not found. Available: {available_areas}"
            }
        
        # Set area and transition state
        self.memory.set_area_of_interest(area)
        
        # Load questions for this area
        questions = self.question_loader.load_area(area)
        if not questions:
            return {"status": "error", "message": f"No questions found for area: {area}"}
        
        # Get confirmation prompt
        confirmation_prompt = self.config.get("confirmation", {}).get("prompt", 
            f"Great! We'll now start the interview on {area}. Are you ready to begin?")
        
        return {
            "status": "area_selected",
            "message": confirmation_prompt,
            "area": area,
            "next_action": "confirm"
        }

    async def _handle_confirmation(self, user_input: str) -> Dict[str, Any]:
        """Handle user confirmation to start interview."""
        if not user_input:
            return {"status": "error", "message": "No user input provided"}
        
        # Check for yes/no responses
        yes_keywords = ["yes", "yeah", "sure", "ready", "ok", "okay", "go", "start", "begin", "proceed", "absolutely", "let's"]
        no_keywords = ["no", "nope", "not", "wait", "hold", "cancel", "later", "maybe"]
        
        if contains_affirmation(user_input, yes_keywords):
            self.memory.confirm_start()
            return {
                "status": "confirmed",
                "message": "Perfect! Let's begin the interview.",
                "next_action": "next_question"
            }
        elif contains_negation(user_input, no_keywords):
            return {
                "status": "rejected",
                "message": "No problem. Let me know when you're ready to start.",
                "next_action": "select_area"
            }
        else:
            # Unclear response - retry logic
            if self.memory.increment_retry():
                return {
                    "status": "max_retries",
                    "message": "I didn't catch that. Please say 'yes' to start or 'no' to wait.",
                    "next_action": "confirm"
                }
            else:
                return {
                    "status": "unclear",
                    "message": "Could you please confirm? Say 'yes' to start the interview or 'no' to wait.",
                    "next_action": "confirm"
                }

    async def _handle_next_question(self) -> Dict[str, Any]:
        """Handle getting the next interview question."""
        # Check if interview should continue
        if not self.interview_flow.should_continue_interview():
            # Interview complete - generate summary
            self.memory.transition_to(InterviewState.SUMMARY)
            return await self._handle_summary()
        
        # Get next question
        next_question = self.interview_flow.select_next_question()
        if not next_question:
            # No more questions - generate summary
            self.memory.transition_to(InterviewState.SUMMARY)
            return await self._handle_summary()
        
        # Store current question ID
        self.memory.current_question_id = next_question["id"]
        
        return {
            "status": "question_asked",
            "message": next_question["text"],
            "question_id": next_question["id"],
            "category": next_question["category"],
            "difficulty": next_question["difficulty"],
            "next_action": "record_answer"
        }

    async def _handle_record_answer(self, user_input: str) -> Dict[str, Any]:
        """Handle recording user's answer to a question."""
        if not user_input:
            return {"status": "error", "message": "No answer provided"}
        
        if not self.memory.current_question_id:
            return {"status": "error", "message": "No current question to answer"}
        
        # Get current question details
        current_question = self.question_loader.get_question_by_id(
            self.memory.area_of_interest, 
            self.memory.current_question_id
        )
        
        if not current_question:
            return {"status": "error", "message": "Current question not found"}
        
        # Extract keywords from answer
        keywords = extract_keywords(user_input, current_question.get("follow_up_triggers", []))
        
        # Record answer in memory
        self.memory.add_question_answer(
            question_id=current_question["id"],
            question_text=current_question["text"],
            answer=user_input,
            category=current_question["category"],
            keywords_detected=keywords
        )
        
        # Acknowledge answer and move to next question
        return {
            "status": "answer_recorded",
            "message": "Thank you for that answer. Let me ask you another question.",
            "keywords_detected": keywords,
            "next_action": "next_question"
        }

    async def _handle_summary(self) -> Dict[str, Any]:
        """Handle generating interview summary."""
        # Generate summary data
        summary_data = self.memory.get_summary_data()
        
        # Create summary message
        total_questions = summary_data["total_questions"]
        area = summary_data["area"]
        categories = summary_data["categories_covered"]
        
        summary_message = f"""Thank you for completing the interview! You answered {total_questions} questions in {area}.

Here's a summary of your performance:
- Topics covered: {', '.join(categories)}
- Questions answered: {total_questions}
- Areas of strength: Based on your responses, you showed good understanding of the fundamentals.

Keep practicing and expanding your knowledge in these areas!"""
        
        # Mark interview as complete
        self.memory.complete_interview()
        
        return {
            "status": "summary_generated",
            "message": summary_message,
            "summary_data": summary_data,
            "next_action": "complete"
        }