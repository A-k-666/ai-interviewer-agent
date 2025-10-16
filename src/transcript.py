from datetime import datetime
import json
from livekit.agents import JobContext
from livekit.agents.voice import AgentSession

async def transcript(ctx: JobContext, session: AgentSession):
    current_date = datetime.now().strftime("%Y%m%d_%H%M%S")

    filename = f"./transcripts/transcript_{ctx.room.name}_{current_date}.json"
        
    with open(filename, 'w') as f:
        json.dump(session.history.to_dict(), f, indent=2)

    return
