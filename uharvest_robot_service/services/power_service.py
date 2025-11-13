from typing import Dict, Any
import asyncio

class PowerService:
    """Service for managing robot power status"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_power_status(self) -> Dict[str, int]:
        """
        Get robot power status including battery level, charging state, and emergency button.
        
        Returns:
            Dictionary with battery, chargeFlag, and emergencyButton
            
        Format:
            - battery: power level (0-100%)
            - chargeFlag: charging status 
              (2=Charging at station, 3=Adapter charging, 8=Connecting to pile, other=not charging)
            - emergencyButton: emergency stop state (0=pressed, 1=released)
        """
        try:
            power_status = await self.ros_interface.get_power_status()
            return power_status
        except Exception as e:
            raise Exception(f"Failed to get power status: {str(e)}")
    
    async def get_battery_level(self) -> int:
        """
        Get current battery level.
        
        Returns:
            Battery percentage (0-100)
        """
        try:
            return self.ros_interface.latest_battery
        except Exception as e:
            raise Exception(f"Failed to get battery level: {str(e)}")
    
    async def is_charging(self) -> bool:
        """
        Check if robot is currently charging.
        
        Returns:
            True if charging, False otherwise
        """
        try:
            return self.ros_interface.latest_charging
        except Exception as e:
            raise Exception(f"Failed to get charging status: {str(e)}")
    
    async def is_emergency_active(self) -> bool:
        """
        Check if emergency stop is active.
        
        Returns:
            True if emergency stop is pressed, False otherwise
        """
        try:
            return self.ros_interface.latest_emergency
        except Exception as e:
            raise Exception(f"Failed to get emergency status: {str(e)}")
    
    def _convert_charging_to_flag(self, is_charging: bool, emergency_active: bool) -> int:
        """
        Convert charging boolean to chargeFlag format.
        
        Args:
            is_charging: Whether robot is charging
            emergency_active: Whether emergency stop is active
            
        Returns:
            Charge flag integer
        """
        if emergency_active:
            return 0  # Not charging due to emergency
        elif is_charging:
            # For now, assume charging at station (2)
            # In a real implementation, this would differentiate between:
            # 2 = Charging at station
            # 3 = Adapter charging  
            # 8 = Connecting to charging pile
            return 2
        else:
            return 0  # Not charging
