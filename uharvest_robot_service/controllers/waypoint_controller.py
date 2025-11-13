from fastapi import APIRouter, HTTPException, Depends
from typing import List
import logging

from models.schemas import WaypointsResponse, WaypointCreateRequest, WaypointUpdateRequest, StatusResponse, WaypointGotoRequest
from services.waypoint_service import WaypointService

logger = logging.getLogger(__name__)

class WaypointController:
    """Controller for waypoint-related API endpoints"""
    
    def __init__(self, waypoint_service: WaypointService):
        self.waypoint_service = waypoint_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["waypoints"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.get("/waypoints", response_model=WaypointsResponse)
        async def get_waypoints():
            """
            Get all available waypoints.
            
            Returns a list of waypoints with their names, types, and poses.
            Currently returns mock data as specified in requirements.
            """
            try:
                logger.info("Getting waypoints list")
                waypoints = await self.waypoint_service.get_waypoints()
                return WaypointsResponse(waypoints=waypoints)
            except Exception as e:
                logger.error(f"Failed to get waypoints: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/waypoints", response_model=StatusResponse)
        async def create_waypoint(request: WaypointCreateRequest):
            """
            Create a new waypoint.
            
            Args:
                request: Waypoint creation request with name, type, and pose
            
            Returns:
                Success status
            """
            try:
                logger.info(f"Creating waypoint: {request.name}")
                success = await self.waypoint_service.add_waypoint(
                    name=request.name,
                    waypoint_type=request.type,
                    x=request.pose.x,
                    y=request.pose.y,
                    theta=request.pose.theta
                )
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to create waypoint")
                    
            except Exception as e:
                logger.error(f"Failed to create waypoint: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.put("/waypoints/{waypoint_name}", response_model=StatusResponse)
        async def update_waypoint(waypoint_name: str, request: WaypointUpdateRequest):
            """
            Update an existing waypoint.
            
            Args:
                waypoint_name: Name of waypoint to update
                request: Updated waypoint data
            
            Returns:
                Success status
            """
            try:
                logger.info(f"Updating waypoint: {waypoint_name}")
                success = await self.waypoint_service.update_waypoint(
                    name=waypoint_name,
                    x=request.pose.x,
                    y=request.pose.y,
                    theta=request.pose.theta
                )
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=404, detail="Waypoint not found")
                    
            except Exception as e:
                logger.error(f"Failed to update waypoint: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.delete("/waypoints/{waypoint_name}", response_model=StatusResponse)
        async def delete_waypoint(waypoint_name: str):
            """
            Delete a waypoint.
            
            Args:
                waypoint_name: Name of waypoint to delete
            
            Returns:
                Success status
            """
            try:
                logger.info(f"Deleting waypoint: {waypoint_name}")
                success = await self.waypoint_service.delete_waypoint(waypoint_name)
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=404, detail="Waypoint not found")
                    
            except Exception as e:
                logger.error(f"Failed to delete waypoint: {e}")
                raise HTTPException(status_code=500, detail=str(e))

        @self.router.post("/goto", response_model=StatusResponse)
        async def goto_waypoint(request: WaypointGotoRequest):
            """
            Navigate to a waypoint by name.
            
            Args:
                request: Request containing waypoint name to navigate to
            
            Returns:
                Success status
            """
            try:
                logger.info(f"Navigating to waypoint: {request.point}")
                success = await self.waypoint_service.navigate_to_waypoint(request.point)
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=404, detail="Waypoint not found")
                    
            except Exception as e:
                logger.error(f"Failed to navigate to waypoint: {e}")
                raise HTTPException(status_code=500, detail=str(e))
