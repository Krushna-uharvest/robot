from fastapi import APIRouter, HTTPException
import logging

from models.schemas import NavStatusResponse, StatusResponse, NavigationCommandRequest, GoalRequest
from services.navigation_service import NavigationService

logger = logging.getLogger(__name__)

class NavigationController:
    """Controller for navigation-related API endpoints"""
    
    def __init__(self, navigation_service: NavigationService):
        self.navigation_service = navigation_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["navigation"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.get("/nav-status", response_model=NavStatusResponse)
        async def get_nav_status():
            """
            Get robot navigation status in real-time.
            
            Status is automatically updated from /robot/status ROS topic.
            
            Returns navigation state with:
            - res: Navigation phase (1=start, 3=result, 6=normal)
            - reason: Result code (0=success/normal, 1=failed for res=3)
            - goal: Name of navigation target (mapped from ROS waypoint)
            - dist: Distance to target in meters (kept as 0.0)
            - mileage: Distance traveled during navigation
            """
            try:
                logger.info("Getting navigation status")
                nav_status = await self.navigation_service.get_nav_status()
                return NavStatusResponse(**nav_status)
            except Exception as e:
                logger.error(f"Failed to get navigation status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/navigation/goal", response_model=StatusResponse)
        async def set_navigation_goal(request: GoalRequest):
            """
            Set a navigation goal.
            
            Args:
                request: Goal request with waypoint name or coordinates
            
            Returns:
                Success status
            """
            try:
                # Check if coordinates are provided
                if request.x is not None and request.y is not None and request.theta is not None:
                    # Navigate to coordinates
                    logger.info(f"Setting navigation goal to coordinates: x={request.x}, y={request.y}, theta={request.theta}")
                    success = await self.navigation_service.start_navigation_to_coordinates(
                        request.x, request.y, request.theta, request.goal_name or ""
                    )
                elif request.goal_name:
                    # Navigate to named waypoint
                    logger.info(f"Setting navigation goal to waypoint: {request.goal_name}")
                    success = await self.navigation_service.start_navigation(request.goal_name)
                else:
                    # Neither coordinates nor waypoint name provided
                    raise HTTPException(status_code=400, detail="Either goal_name or coordinates (x, y, theta) must be provided")
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to set navigation goal")
                    
            except Exception as e:
                logger.error(f"Failed to set navigation goal: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/navigation/command", response_model=StatusResponse)
        async def send_navigation_command(request: NavigationCommandRequest):
            """
            Send navigation command (pause, resume, cancel_current, cancel_all).
            
            Args:
                request: Navigation command request
            
            Returns:
                Success status
            """
            try:
                logger.info(f"Sending navigation command: {request.command}")
                
                if request.command == "pause":
                    success = await self.navigation_service.pause_navigation()
                elif request.command == "resume":
                    success = await self.navigation_service.resume_navigation()
                elif request.command == "cancel_current":
                    success = await self.navigation_service.cancel_navigation()
                elif request.command == "cancel_all":
                    success = await self.navigation_service.cancel_navigation()
                else:
                    raise HTTPException(status_code=400, detail="Invalid navigation command")
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to execute navigation command")
                    
            except Exception as e:
                logger.error(f"Failed to send navigation command: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/navigation/current-goal")
        async def get_current_goal():
            """
            Get information about the current navigation goal.
            
            Returns:
                Current goal information
            """
            try: 
                logger.info("Getting current navigation goal")
                goal_info = await self.navigation_service.get_current_goal()
                return goal_info
            except Exception as e:
                logger.error(f"Failed to get current goal: {e}")
                raise HTTPException(status_code=500, detail=str(e))
