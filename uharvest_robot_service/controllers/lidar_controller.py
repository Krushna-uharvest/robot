from fastapi import APIRouter, HTTPException
import logging

from models.schemas import LidarScanData
from services.lidar_service import LidarService

logger = logging.getLogger(__name__)

class LidarController:
    """Controller for LiDAR-related API endpoints"""
    
    def __init__(self, lidar_service: LidarService):
        self.lidar_service = lidar_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["lidar"])
        self._setup_routes()
    
    def _setup_routes(self):
        @self.router.get("/scan/data", response_model=LidarScanData)
        async def get_scan_data():
            """Get latest LiDAR scan data"""
            try:
                scan_data = await self.lidar_service.get_scan_data()
                return scan_data
            except Exception as e:
                logger.error(f"Failed to get scan data: {e}")
                raise HTTPException(status_code=500, detail=f"Failed to get scan data: {str(e)}")
