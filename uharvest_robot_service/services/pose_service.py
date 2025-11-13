from typing import Dict, Any

class PoseService:
    """Service for managing robot pose data"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_pose(self) -> Dict[str, Any]:
        """Get robot's current pose in map frame"""
        return await self.ros_interface.get_pose()
