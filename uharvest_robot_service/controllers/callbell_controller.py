"""
Callbell Controller
FastAPI endpoints for callbell commands
"""
import logging
from fastapi import APIRouter, HTTPException
from models.schemas import CallbellRequest, StatusResponse
from services.callbell_service import CallbellService

logger = logging.getLogger(__name__)

class CallbellController:
    """Controller for callbell API endpoint"""
    
    def __init__(self, callbell_service: CallbellService):
        self.callbell_service = callbell_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["callbell"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.post("/callbell", response_model=StatusResponse)
        async def send_callbell_command(request: CallbellRequest):
            """
            Send callbell command to robot
            
            Publishes the callbell value to /callbell ROS topic
            """
            try:
                result = await self.callbell_service.send_callbell_command(request.callbell)
                return StatusResponse(status=result["status"])
            except Exception as e:
                logger.error(f"Callbell command failed: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to send callbell command: {str(e)}")
