import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource

def generate_launch_description():
    # Get the directories of the packages
    description_pkg_dir = get_package_share_directory('proto_description')

    # Paths to the launch files
    robot_state_publisher_launch = os.path.join(description_pkg_dir, 'launch', 'robot_state.launch.py')
    nodes_launch = os.path.join(description_pkg_dir, 'launch', 'nodes.launch.py')
    rplidar_launch = os.path.join(description_pkg_dir, 'launch', 'rplidar.launch.py')

    # Create the launch description that includes the other launch files
    ld = LaunchDescription()

    # Include the robot_state_publisher launch file
    ld.add_action(
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(robot_state_publisher_launch)
        )
    )

    # Include the drivers nodes launch file
    ld.add_action(
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(nodes_launch)
        )
    )

    # Include the RPLIDAR launch file
    ld.add_action(
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(rplidar_launch)
        )
    )

    # Include the camera launch file

    return ld