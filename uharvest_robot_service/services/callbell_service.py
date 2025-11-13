"""
Callbell Service
Handles business logic for callbell commands
"""
import logging
from ros.ros_interface import RosInterface

logger = logging.getLogger(__name__)

class CallbellService:
    """Service for handling callbell commands"""
    
    def __init__(self, ros_interface: RosInterface):
        self.ros_interface = ros_interface
        
    async def send_callbell_command(self, value: int) -> dict:
        """Send callbell command to robot"""
        try:
            await self.ros_interface.send_callbell(value)
            logger.info(f"Sent callbell command: {value}")
            return {"status": "success", "message": f"Callbell command {value} sent successfully"}
        except Exception as e:
            logger.error(f"Failed to send callbell command: {e}")
            return {"status": "error", "message": str(e)}
