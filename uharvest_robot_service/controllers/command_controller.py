from fastapi import APIRouter, HTTPException
import logging

from models.schemas import StatusResponse
from services.command_service import CommandService

logger = logging.getLogger(__name__)

class CommandController:
    """Controller for robot command API endpoints"""
    
    def __init__(self, command_service: CommandService):
        self.command_service = command_service
        self.router = APIRouter(prefix="/api/v1/cmd", tags=["commands"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.post("/cancel_goal", response_model=StatusResponse)
        async def cancel_goal():
            """
            Cancel the current navigation goal.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Canceling current goal")
                success = await self.command_service.cancel_goal()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to cancel goal")
                    
            except Exception as e:
                logger.error(f"Failed to cancel goal: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/cancel_all_goals", response_model=StatusResponse)
        async def cancel_all_goals():
            """
            Cancel all queued navigation goals.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Canceling all goals")
                success = await self.command_service.cancel_all_goals()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to cancel all goals")
                    
            except Exception as e:
                logger.error(f"Failed to cancel all goals: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/pause", response_model=StatusResponse)
        async def pause_navigation():
            """
            Pause current navigation.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Pausing navigation")
                success = await self.command_service.pause_navigation()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to pause navigation")
                    
            except Exception as e:
                logger.error(f"Failed to pause navigation: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/resume", response_model=StatusResponse)
        async def resume_navigation():
            """
            Resume paused navigation.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Resuming navigation")
                success = await self.command_service.resume_navigation()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to resume navigation")
                    
            except Exception as e:
                logger.error(f"Failed to resume navigation: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/emergency_stop", response_model=StatusResponse)
        async def emergency_stop():
            """
            Trigger emergency stop.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Executing emergency stop")
                success = await self.command_service.emergency_stop()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to execute emergency stop")
                    
            except Exception as e:
                logger.error(f"Failed to execute emergency stop: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.post("/reset", response_model=StatusResponse)
        async def reset_system():
            """
            Reset robot system to initial state.
            
            Returns:
                Success status response
            """
            try:
                logger.info("Resetting system")
                success = await self.command_service.reset_system()
                
                if success:
                    return StatusResponse(status="success")
                else:
                    raise HTTPException(status_code=400, detail="Failed to reset system")
                    
            except Exception as e:
                logger.error(f"Failed to reset system: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/status")
        async def get_command_status():
            """
            Get status of recent commands and system state.
            
            Returns:
                Command status information
            """
            try:
                logger.info("Getting command status")
                status = await self.command_service.get_command_status()
                return status
            except Exception as e:
                logger.error(f"Failed to get command status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
