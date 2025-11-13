from fastapi import APIRouter, HTTPException
import logging

from models.schemas import StatusResponse, SpeedRequest, VelocityRequest, VelocityResponse
from services.velocity_service import VelocityService

logger = logging.getLogger(__name__)

class VelocityController:
    """Controller for velocity and speed control API endpoints"""
    
    def __init__(self, velocity_service: VelocityService):
        self.velocity_service = velocity_service
        self.router = APIRouter(prefix="/api/v1", tags=["velocity"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.post("/cmd/max_speed", response_model=StatusResponse)
        async def set_max_speed(request: SpeedRequest):
            """
            Set maximum robot speed.
            
            Args:
                request: Speed request with value between 0.3 and 1.0 m/s
            
            Returns:
                Success status response
            """
            try:
                logger.info(f"Setting max speed: {request.speed} m/s")
                success = await self.velocity_service.set_max_speed(request.speed)
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to set max speed")
                    
            except ValueError as e:
                logger.error(f"Invalid speed value: {e}")
                raise HTTPException(status_code=400, detail=str(e))
            except Exception as e:
                logger.error(f"Failed to set max speed: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/robot/velocity/max")
        async def get_max_speed():
            """
            Get current maximum speed setting.
            
            Returns:
                Maximum speed in m/s
            """
            try:
                logger.info("Getting max speed")
                max_speed = await self.velocity_service.get_max_speed()
                return {"max_speed": max_speed}
            except Exception as e:
                logger.error(f"Failed to get max speed: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/robot/velocity/set", response_model=StatusResponse)
        async def set_velocity(request: VelocityRequest):
            """
            Set robot velocity directly.
            
            Args:
                request: Velocity request with linear and angular components
            
            Returns:
                Success status response
            """
            try:
                logger.info(f"Setting velocity: linear={request.linear_x}, angular={request.angular_z}")
                success = await self.velocity_service.set_velocity(
                    request.linear_x, 
                    request.angular_z
                )
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to set velocity")
                    
            except Exception as e:
                logger.error(f"Failed to set velocity: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/robot/velocity/get", response_model=VelocityResponse)
        async def get_current_velocity():
            """
            Get current robot velocity.
            
            Returns:
                Current linear and angular velocity
            """
            try:
                logger.info("Getting current velocity")
                velocity = await self.velocity_service.get_current_velocity()
                return VelocityResponse(**velocity)
            except Exception as e:
                logger.error(f"Failed to get current velocity: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/robot/motion/stop", response_model=StatusResponse)
        async def stop_robot():
            """
            Stop robot immediately by setting velocity to zero.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Stopping robot")
                success = await self.velocity_service.stop_robot()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to stop robot")
                    
            except Exception as e:
                logger.error(f"Failed to stop robot: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/robot/motion/forward", response_model=StatusResponse)
        async def move_forward():
            """
            Move robot forward at current max speed.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Moving robot forward")
                success = await self.velocity_service.move_forward()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to move forward")
                    
            except Exception as e:
                logger.error(f"Failed to move forward: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/robot/motion/backward", response_model=StatusResponse)
        async def move_backward():
            """
            Move robot backward at current max speed.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Moving robot backward")
                success = await self.velocity_service.move_backward()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to move backward")
                    
            except Exception as e:
                logger.error(f"Failed to move backward: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/robot/motion/rotate_left", response_model=StatusResponse)
        async def rotate_left():
            """
            Rotate robot left (counterclockwise).
            
            Returns:
                Success status response
            """
            try:
                logger.info("Rotating robot left")
                success = await self.velocity_service.rotate_left()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to rotate left")
                    
            except Exception as e:
                logger.error(f"Failed to rotate left: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/robot/motion/rotate_right", response_model=StatusResponse)
        async def rotate_right():
            """
            Rotate robot right (clockwise).
            
            Returns:
                Success status response
            """
            try:
                logger.info("Rotating robot right")
                success = await self.velocity_service.rotate_right()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to rotate right")
                    
            except Exception as e:
                logger.error(f"Failed to rotate right: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/robot/velocity/limits")
        async def get_speed_limits():
            """
            Get speed limits for the robot.
            
            Returns:
                Speed limit information
            """
            try:
                logger.info("Getting speed limits")
                limits = self.velocity_service.get_speed_limits()
                return limits
            except Exception as e:
                logger.error(f"Failed to get speed limits: {e}")
                raise HTTPException(status_code=500, detail=str(e))
