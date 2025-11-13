from typing import Dict, Any

class StuckService:
    """Service for managing robot stuck status"""
    
    def __init__(self, ros_interface):
        self.ros_interface = ros_interface
    
    async def get_stuck_status(self) -> Dict[str, bool]:
        """
        Get robot stuck status.
        
        Returns:
            Dictionary with shouldplay boolean flag
        """
        try:
            stuck_status = await self.ros_interface.get_stuck_status()
            return stuck_status
        except Exception as e:
            raise Exception(f"Failed to get stuck status: {str(e)}")
