from fastapi import APIRouter, HTTPException
import logging

from models.schemas import StuckStatusResponse
from services.stuck_service import StuckService

logger = logging.getLogger(__name__)

class StuckController:
    """Controller for robot stuck status API endpoint"""
    
    def __init__(self, stuck_service: StuckService):
        self.stuck_service = stuck_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["stuck"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.get("/stuck", response_model=StuckStatusResponse)
        async def get_stuck_status():
            """
            Get robot stuck status.
            
            Returns boolean flag indicating if robot is stuck.
            - shouldplay: true if robot is stuck (data = 1), false if not stuck (data = 0)
            """
            try:
                logger.info("Getting robot stuck status")
                stuck_status = await self.stuck_service.get_stuck_status()
                return StuckStatusResponse(**stuck_status)
            except Exception as e:
                logger.error(f"Failed to get stuck status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
