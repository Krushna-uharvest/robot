from typing import Dict, Any

class LidarService:
    """Service for managing LiDAR scan data"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_scan_data(self) -> Dict[str, Any]:
        """Get latest LiDAR scan data"""
        return await self.ros_interface.get_lidar_data()
