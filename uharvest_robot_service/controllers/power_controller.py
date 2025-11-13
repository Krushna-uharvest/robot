from fastapi import APIRouter, HTTPException
import logging

from models.schemas import PowerStatusResponse
from services.power_service import PowerService

logger = logging.getLogger(__name__)

class PowerController:
    """Controller for power-related API endpoints"""
    
    def __init__(self, power_service: PowerService):
        self.power_service = power_service
        self.router = APIRouter(prefix="/api/v1/robot", tags=["power"])
        self._setup_routes()
    
    def _setup_routes(self):
        """Setup route handlers"""
        
        @self.router.get("/power-status", response_model=PowerStatusResponse)
        async def get_power_status():
            """
            Get robot power status including battery, charging, and emergency state.
            
            Returns:
                PowerStatusResponse with:
                - battery: Battery level (0-100%)
                - chargeFlag: Charging status (2=station, 3=adapter, 8=connecting, other=not charging)
                - emergencyButton: Emergency state (0=pressed, 1=released)
            """
            try:
                logger.info("Getting power status")
                power_status = await self.power_service.get_power_status()
                return PowerStatusResponse(**power_status)
            except Exception as e:
                logger.error(f"Failed to get power status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/power/battery")
        async def get_battery_level():
            """
            Get current battery level.
            
            Returns:
                Battery percentage (0-100)
            """
            try:
                logger.info("Getting battery level")
                battery_level = await self.power_service.get_battery_level()
                return {"battery": battery_level}
            except Exception as e:
                logger.error(f"Failed to get battery level: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/power/charging")
        async def get_charging_status():
            """
            Get current charging status.
            
            Returns:
                Charging state boolean
            """
            try:
                logger.info("Getting charging status")
                is_charging = await self.power_service.is_charging()
                return {"charging": is_charging}
            except Exception as e:
                logger.error(f"Failed to get charging status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
        
        @self.router.get("/power/emergency")
        async def get_emergency_status():
            """
            Get emergency stop status.
            
            Returns:
                Emergency state boolean
            """
            try:
                logger.info("Getting emergency status")
                emergency_active = await self.power_service.is_emergency_active()
                return {"emergency": emergency_active}
            except Exception as e:
                logger.error(f"Failed to get emergency status: {e}")
                raise HTTPException(status_code=500, detail=str(e))
