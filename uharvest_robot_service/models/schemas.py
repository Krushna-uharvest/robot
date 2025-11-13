from pydantic import BaseModel, Field
from typing import List, Optional
from enum import Enum

class WaypointType(str, Enum):
    """Enum for waypoint types"""
    DELIVERY = "delivery"
    PRODUCTION = "production"
    CHARGING = "charging"
    RECYCLING = "recycling"

class WaypointPose(BaseModel):
    """3D pose for waypoint position and orientation"""
    x: float = Field(..., description="X coordinate in meters")
    y: float = Field(..., description="Y coordinate in meters") 
    theta: float = Field(..., description="Orientation in radians")

class Waypoint(BaseModel):
    """Waypoint data structure"""
    name: str = Field(..., description="Unique waypoint name")
    type: WaypointType = Field(..., description="Type of waypoint")
    pose: WaypointPose = Field(..., description="Waypoint position and orientation")

class WaypointsResponse(BaseModel):
    """Response model for waypoints list"""
    waypoints: List[Waypoint] = Field(..., description="List of available waypoints")

class WaypointCreateRequest(BaseModel):
    """Request model for creating a new waypoint"""
    name: str = Field(..., description="Unique waypoint name")
    type: WaypointType = Field(..., description="Type of waypoint")
    pose: WaypointPose = Field(..., description="Waypoint position and orientation")

class WaypointUpdateRequest(BaseModel):
    """Request model for updating an existing waypoint"""
    pose: WaypointPose = Field(..., description="New waypoint position and orientation")
    type: Optional[WaypointType] = Field(None, description="Optional new waypoint type")

class PowerStatusResponse(BaseModel):
    """Response model for robot power status"""
    battery: int = Field(..., ge=0, le=100, description="Battery level percentage (0-100)")
    chargeFlag: int = Field(..., description="Charging status flag")
    emergencyButton: int = Field(..., description="Emergency button state (0=pressed, 1=released)")

class NavigationState(int, Enum):
    """Enum for navigation states"""
    START_NAVIGATION = 1
    NAVIGATION_RESULT = 3  
    MANUAL_CANCELLATION = 4
    NORMAL_STATUS = 6

class NavStatusResponse(BaseModel):
    """Response model for navigation status"""
    res: int = Field(..., description="Navigation phase state")
    reason: int = Field(..., description="Result code for current phase")
    goal: str = Field(..., description="Name of navigation target")
    dist: float = Field(..., ge=0, description="Distance to target in meters")
    mileage: float = Field(..., ge=0, description="Distance traveled in meters")

class StatusResponse(BaseModel):
    """Generic success/failure response"""
    status: str = Field(..., description="Operation status (success/failure)")

class SpeedRequest(BaseModel):
    """Request model for setting maximum speed"""
    speed: float = Field(..., ge=0.3, le=1.0, description="Maximum speed in m/s (0.3-1.0)")

class VelocityRequest(BaseModel):
    """Request model for setting robot velocity"""
    linear_x: float = Field(..., description="Linear velocity in m/s")
    angular_z: float = Field(..., description="Angular velocity in rad/s")

class VelocityResponse(BaseModel):
    """Response model for current velocity"""
    linear_x: float = Field(..., description="Current linear velocity in m/s")
    angular_z: float = Field(..., description="Current angular velocity in rad/s")

class NavigationCommand(str, Enum):
    """Enum for navigation commands"""
    PAUSE = "pause"
    RESUME = "resume" 
    CANCEL_CURRENT = "cancel_current"
    CANCEL_ALL = "cancel_all"

class NavigationCommandRequest(BaseModel):
    """Request model for navigation commands"""
    command: NavigationCommand = Field(..., description="Navigation command to execute")

class GoalRequest(BaseModel):
    """Request model for setting navigation goal"""
    goal_name: Optional[str] = Field(None, description="Name of target waypoint")
    x: Optional[float] = Field(None, description="X coordinate (if not using named waypoint)")
    y: Optional[float] = Field(None, description="Y coordinate (if not using named waypoint)")
    theta: Optional[float] = Field(None, description="Orientation (if not using named waypoint)")

class SystemStatus(BaseModel):
    """System status information"""
    hostname: str = Field(..., description="Robot hostname")
    ip_address: str = Field(..., description="Robot IP address")
    uptime: str = Field(..., description="System uptime")
    ros_distro: str = Field(..., description="ROS 2 distribution")

class StuckStatusResponse(BaseModel):
    """Response model for robot stuck status"""
    shouldplay: bool = Field(..., description="Boolean flag indicating if robot is stuck (true=stuck, false=not stuck)")

class CallbellRequest(BaseModel):
    """Request model for callbell command"""
    callbell: int = Field(..., description="Callbell command value")
    
class RobotPose(BaseModel):
    """Current robot pose"""
    x: float = Field(..., description="X coordinate in map frame")
    y: float = Field(..., description="Y coordinate in map frame") 
    theta: float = Field(..., description="Orientation in map frame")

class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Overall system health")
    ros_status: bool = Field(..., description="ROS node status")
    timestamp: str = Field(..., description="Status check timestamp")

class ErrorResponse(BaseModel):
    """Error response model"""
    error: str = Field(..., description="Error message")
    code: int = Field(..., description="Error code")
    timestamp: str = Field(..., description="Error timestamp")

class WaypointGotoRequest(BaseModel):
    """Request model for navigating to a waypoint"""
    point: str = Field(..., description="Name of waypoint to navigate to")

class MapOffsets(BaseModel):
    """Map offsets data"""
    x: int = Field(..., description="X offset in pixels")
    y: int = Field(..., description="Y offset in pixels")

class MapOriginPose(BaseModel):
    """Map origin pose data"""
    x: float = Field(..., description="Origin X coordinate in meters")
    y: float = Field(..., description="Origin Y coordinate in meters")
    theta: float = Field(..., description="Origin orientation in radians")

class MapMetadata(BaseModel):
    """Map metadata structure"""
    offsets: MapOffsets = Field(..., description="Map pixel offsets")
    origin_pose: MapOriginPose = Field(..., description="Map origin pose")
    x_size: float = Field(..., description="Map width in meters")
    y_size: float = Field(..., description="Map height in meters")
    resolution: float = Field(..., description="Map resolution in meters per pixel")

class MapResponse(BaseModel):
    """Response model for map data"""
    image: str = Field(..., description="Base64-encoded JPEG map image")
    metadata: MapMetadata = Field(..., description="Map metadata")

# LiDAR Schemas
class LidarPoint(BaseModel):
    """Individual LiDAR point with Cartesian coordinates"""
    x: float = Field(..., description="X coordinate in meters")
    y: float = Field(..., description="Y coordinate in meters") 
    distance: float = Field(..., description="Distance from sensor in meters")

class LidarScanData(BaseModel):
    """Response model for LiDAR scan data"""
    points: List[LidarPoint] = Field(default=[], description="List of LiDAR points")
    timestamp: str = Field(..., description="Timestamp when data was received")
    total_points: int = Field(..., description="Total number of valid points")
