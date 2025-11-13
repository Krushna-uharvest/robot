from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    # Include path to start_hardware.launch.py
    start_hardware_launch = PathJoinSubstitution([
        FindPackageShare('proto_description'),
        'launch',
        'start_hardware.launch.py'
    ])

    # Include path to nav.launch.py
    nav_launch = PathJoinSubstitution([
        FindPackageShare('proto_navigation'),
        'launch',
        'nav.launch.py'
    ])

    # Path to map file
    map_yaml_file = '/home/Uharvest/ros2_ws/src/proto_navigation/maps/proto2.yaml'

    # Node for ip_cam_compressed
    ip_cam_node = Node(
        package='ip_cam_ros_2',
        executable='ip_cam_compressed',
        name='ip_cam_node',
        parameters=[{'cam': '/dev/video0'}],
        output='screen'
    )

    return LaunchDescription([
        # Launch hardware
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(start_hardware_launch)
        ),

        # Launch navigation stack with the map
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(nav_launch),
            launch_arguments={'map': map_yaml_file}.items()
        ),

        # Launch IP camera node
        ip_cam_node,
    ])
