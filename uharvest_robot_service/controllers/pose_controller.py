from fastapi import APIRouter, HTTPException
import logging

from models.schemas import RobotPose
from services.pose_service import PoseService

logger = logging.getLogger(__name__)

class PoseController:
    """Controller for robot pose-related API endpoints"""
    
    def __init__(self, pose_service: PoseService):
        self.pose_service = pose_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["pose"])
        self._setup_routes()
    
    def _setup_routes(self):
        @self.router.get("/pose", response_model=RobotPose)
        async def get_pose():
            """Get robot's current pose in map frame"""
            try:
                pose_data = await self.pose_service.get_pose()
                return pose_data
            except Exception as e:
                logger.error(f"Failed to get pose: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to get pose: {str(e)}")
