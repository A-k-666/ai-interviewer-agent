"""Main interviewer agent logic."""

import asyncio
import json
import logging
from pathlib import Path
from typing import Optional
from livekit.agents import Agent, RunContext
from livekit.agents.llm import function_tool

from src.memory_manager import MemoryManager
from src.question_loader import QuestionLoader
from src.interview_flow import InterviewFlow
from src.utils import contains_affirmation, contains_negation, clean_text

logger = logging.getLogger("interviewer_agent")


class InterviewerAgent(Agent):
    """AI Interviewer Agent that conducts technical interviews."""
    
    def __init__(self):
        """Initialize the interviewer agent."""
        # Load agent configuration
        config_path = Path("config/agent_config.json")
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = json.load(f)
        
        # Initialize components
        self.memory = MemoryManager()
        self.question_loader = QuestionLoader()
        self.interview_flow = None  # Will be initialized after area selection
        
        # Load interview settings
        settings = self.config.get('interview_settings', {})
        self.min_questions = settings.get('min_questions', 5)
        self.max_questions = settings.get('max_questions', 10)
        
        # Load greeting and area prompt
        self.greeting_message = self.config.get('greeting', {}).get('default_message', 
            "Hello! I'm your AI interviewer today.")
        self.area_prompt = self.config.get('area_selection', {}).get('prompt', 
            "Which area would you like to be interviewed on?")
        
        # Build instructions
        instructions = self._build_instructions()
        
        super().__init__(instructions=instructions)
        
    def _build_instructions(self) -> str:
        """Build the agent instructions from config.
        
        Returns:
            Instruction string for the agent
        """
        system_prompt = self.config.get('system_prompt', '')
        base_instructions = self.config.get('instructions', '')
        greeting_msg = self.config.get('greeting', {}).get('default_message', '')
        area_prompt = self.config.get('area_selection', {}).get('prompt', '')
        
        instructions = f"""{system_prompt}

{base_instructions}

YOUR GREETING MESSAGE (say this when user greets you):
"{greeting_msg} {area_prompt}"

CRITICAL WORKFLOW - FOLLOW THIS EXACT SEQUENCE:

PHASE 1 - GREETING:
1. When user greets → respond with YOUR GREETING MESSAGE above
2. Wait for user to mention area of interest

PHASE 2 - AREA SELECTION:
3. When user mentions area (e.g. "AI") → call set_interview_area(area="AI")
4. After tool returns confirmation prompt → speak that prompt to ask if ready

PHASE 3 - CONFIRMATION:
5. Wait for user response (yes/no/ready etc)
6. Call process_user_confirmation() to check their response
7. If confirmed → call get_next_question() to get first question
8. Speak the question to user and WAIT for their answer

PHASE 4 - INTERVIEW LOOP:
9. When user answers with substantive content → call record_answer()
10. After recording → call get_next_question() for next question
11. Speak next question and WAIT for answer
12. Repeat steps 9-11 until get_next_question() returns "interview_complete"

PHASE 5 - SUMMARY:
13. When interview complete → call generate_summary()
14. Speak the summary to conclude interview

CRITICAL: Only call ONE tool per turn, then wait for user response!

IMPORTANT RULES:
- Speak naturally like a human interviewer, avoid robotic phrases
- Never say "yes/no" or "yes or no" - ask naturally "Are you ready to begin?"
- Ask ONE question at a time and wait for answers
- Provide brief, encouraging acknowledgment after answers before getting next question
- Keep responses conversational and professional
- Do not repeat questions already asked
- NEVER pass the user's speech as an argument - tools will access it automatically
- DO NOT call process_user_confirmation until you've asked the confirmation question
"""
        
        return instructions
    
    @function_tool
    async def set_interview_area(self, context: RunContext, area: str):
        """Set the interview area based on user input.
        
        This tool should be called when the user specifies what area they want to be interviewed on.
        
        Args:
            area: The area of interest (e.g., 'AI', 'Python', 'Machine Learning')
        """
        logger.info(f"Setting interview area to: {area}")
        
        # Normalize area name
        area_upper = area.upper()
        
        # Try to load questions for this area
        available_areas = self.question_loader.get_available_areas()
        
        if area_upper not in available_areas:
            logger.warning(f"Area '{area}' not found. Available: {available_areas}")
            return f"I don't have questions for {area} yet. Available areas: {', '.join(available_areas)}. Which area would you prefer?"
        
        # Set the area
        self.memory.set_area_of_interest(area_upper)
        
        # Initialize interview flow
        self.interview_flow = InterviewFlow(
            question_loader=self.question_loader,
            memory_manager=self.memory,
            min_questions=self.min_questions,
            max_questions=self.max_questions
        )
        
        # Get confirmation prompt
        confirmation = self.config.get('confirmation', {})
        prompt = confirmation.get('prompt', 'Are you ready to begin?')
        prompt = prompt.format(area=area_upper)
        
        return prompt
    
    @function_tool
    async def process_user_confirmation(self, context: RunContext):
        """Process the user's confirmation response.
        
        This tool checks if the user is ready to start the interview based on their last message.
        
        WHEN TO CALL THIS:
        - ONLY after you have asked if they are ready to begin
        - ONLY when expecting a yes/no response about starting
        - NOT when user is answering interview questions
        - NOT during regular conversation
        """
        # Get the last user message from context
        user_response = ""
        if hasattr(context, 'messages') and context.messages:
            # Get the last user message
            for msg in reversed(context.messages):
                if msg.role == 'user':
                    user_response = msg.content
                    break
        
        logger.info(f"Processing confirmation from user message: {user_response}")
        
        confirmation_config = self.config.get('confirmation', {})
        acceptance_keywords = confirmation_config.get('accept_keywords', ['yes', 'ready'])
        rejection_keywords = confirmation_config.get('reject_keywords', ['no', 'wait'])
        
        if contains_affirmation(user_response, acceptance_keywords):
            self.memory.confirm_start()
            logger.info("Interview confirmed and started")
            return "User confirmed - start interview. Call get_next_question() now."
        elif contains_negation(user_response, rejection_keywords):
            logger.info("Interview start rejected by user")
            return "User is not ready yet. Wait for them to be ready."
        else:
            return "Response unclear. Please ask again in a different way."
    
    @function_tool
    async def get_next_question(self, context: RunContext):
        """Get the next interview question dynamically.
        
        This tool selects the next question based on the interview history and context.
        Use this after the candidate has answered the previous question.
        """
        logger.info("Getting next question")
        
        if not self.interview_flow:
            return "Interview not initialized. Please set the area first."
        
        # Check if we should continue
        if not self.interview_flow.should_continue_interview():
            logger.info("Interview complete - ending")
            return "interview_complete"
        
        # Select next question
        next_question = self.interview_flow.select_next_question()
        
        if not next_question:
            logger.info("No more questions available")
            return "interview_complete"
        
        # Mark question as current
        self.memory.set_current_question(next_question['id'])
        
        logger.info(f"Selected question: {next_question['id']} - {next_question['text']}")
        
        return next_question['text']
    
    @function_tool
    async def record_answer(self, context: RunContext):
        """Record the candidate's answer to the current question.
        
        This tool saves the user's last message as the answer and extracts relevant keywords.
        
        WHEN TO CALL THIS:
        - After you have asked a technical interview question
        - When the user provides a substantive answer about AI/ML topics
        - NOT for simple yes/no responses
        - NOT during the greeting or confirmation phase
        """
        # Get the last user message from context
        answer = ""
        if hasattr(context, 'messages') and context.messages:
            for msg in reversed(context.messages):
                if msg.role == 'user':
                    answer = msg.content
                    break
        
        logger.info(f"Recording answer for question: {self.memory.current_question_id}")
        logger.info(f"User answer: {answer}")
        
        if not self.memory.current_question_id:
            return "No active question to answer."
        
        if not answer:
            return "No user answer found."
        
        # Get the current question details
        question = self.question_loader.get_question_by_id(
            self.memory.area_of_interest,
            self.memory.current_question_id
        )
        
        if not question:
            return "Error: Question not found."
        
        # Process the answer and extract keywords
        keywords = self.interview_flow.process_answer(answer, question)
        
        # Store the Q&A
        self.memory.add_question_answer(
            question_id=question['id'],
            question_text=question['text'],
            answer=clean_text(answer),
            category=question.get('category', 'general'),
            keywords_detected=keywords
        )
        
        logger.info(f"Answer recorded. Keywords detected: {keywords}")
        
        return f"Answer recorded. Keywords detected: {keywords}. Now call get_next_question() to continue."
    
    @function_tool
    async def generate_summary(self, context: RunContext):
        """Generate a summary of the interview.
        
        This tool creates a summary of all questions asked and the candidate's performance.
        """
        logger.info("Generating interview summary")
        
        # Mark interview as complete
        self.memory.complete_interview()
        
        # Get summary data
        summary_data = self.memory.get_summary_data()
        
        # Build summary message
        end_config = self.config.get('end_message', {})
        template = end_config.get('template', 'Thank you for completing the interview!')
        
        summary_text = template.format(
            total_questions=summary_data['total_questions'],
            area=summary_data['area']
        )
        
        # Add details about categories covered
        if summary_data['categories_covered']:
            summary_text += f"\n\nYou covered the following areas: {', '.join(summary_data['categories_covered'])}."
        
        # Add a brief performance note
        summary_instructions = end_config.get('summary_instructions', '')
        summary_text += f"\n\n{summary_instructions}"
        
        logger.info(f"Summary generated: {summary_data['total_questions']} questions")
        
        return summary_text
    
    @function_tool
    async def get_interview_status(self, context: RunContext):
        """Get the current status of the interview.
        
        This tool returns information about the interview state.
        """
        status = {
            "area": self.memory.area_of_interest,
            "started": self.memory.interview_started,
            "completed": self.memory.interview_completed,
            "questions_asked": self.memory.get_total_questions(),
            "awaiting_area": self.memory.awaiting_area_selection,
            "awaiting_confirmation": self.memory.awaiting_confirmation,
            "awaiting_answer": self.memory.awaiting_answer
        }
        
        return json.dumps(status)

    async def on_enter(self):
        """Lifecycle hook called when agent enters the session.
        
        This is THE critical fix for the greeting issue!
        """
        logger.info("Agent on_enter() called - starting greeting")
        
        # Wait a bit for session to be ready
        await asyncio.sleep(0.3)
        
        # Build greeting message from config
        greeting_text = f"{self.greeting_message} {self.area_prompt}"
        
        logger.info(f"Saying greeting: {greeting_text}")
        
        # Send greeting to user
        await self.session.say(greeting_text)
        
        logger.info("Greeting sent successfully")

    async def on_exit(self):
        """Lifecycle hook called when agent exits the session."""
        logger.info("Agent on_exit() called - cleaning up")
        
        # Log final stats
        total = self.memory.get_total_questions()
        state = self.memory.current_state.value if hasattr(self.memory, 'current_state') else "unknown"
        
        logger.info(f"Final Stats: {total} questions, State: {state}")
