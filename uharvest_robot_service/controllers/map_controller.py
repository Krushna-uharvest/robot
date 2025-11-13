from fastapi import APIRouter, HTTPException
import logging

from models.schemas import MapResponse
from services.map_service import MapService

logger = logging.getLogger(__name__)

class MapController:
    """Controller for map-related API endpoints"""
    
    def __init__(self, map_service: MapService):
        self.map_service = map_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["map"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.get("/map", response_model=MapResponse)
        async def get_map():
            """
            Get robot map image and metadata.
            
            Returns:
                Map data with base64-encoded JPEG image and metadata including:
                - offsets: Pixel offsets for display
                - origin_pose: Map origin coordinates and orientation
                - x_size, y_size: Map dimensions in meters
                - resolution: Meters per pixel
            """
            try:
                logger.info("Getting map data")
                map_data = await self.map_service.get_map()
                
                if not map_data.get("image") or not map_data.get("metadata"):
                    raise HTTPException(status_code=503, detail="Map data not available")
                
                return MapResponse(
                    image=map_data["image"],
                    metadata=map_data["metadata"]
                )
            except Exception as e:
                logger.error(f"Failed to get map data: {e}")
                raise HTTPException(status_code=500, detail=str(e))
