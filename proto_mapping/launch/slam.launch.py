"""
Launch SLAM using slam_toolbox and map saver for ROS 2 Jazzy
"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, SetEnvironmentVariable
from launch.substitutions import LaunchConfiguration
from launch.conditions import IfCondition
from launch_ros.actions import Node

def generate_launch_description():
    # -----------------------------------------------------------------------
    # Directories and Default Paths
    # -----------------------------------------------------------------------
    navigation_share = get_package_share_directory('proto_navigation')
    mapping_share = get_package_share_directory('proto_mapping')

    default_nav2_params = os.path.join(navigation_share, 'config', 'proto_nav2_params.yaml')
    default_slam_params = os.path.join(mapping_share, 'config', 'slam_params.yaml')
    default_map_file   = os.path.join(navigation_share, 'maps', 'house.yaml')

    # -----------------------------------------------------------------------
    # Launch Arguments
    # -----------------------------------------------------------------------
    declare_params_file = DeclareLaunchArgument(
        'params_file',
        default_value=default_nav2_params,
        description='Full path to the ROS2 parameters file for Nav2'
    )
    declare_slam_params_file = DeclareLaunchArgument(
        'slam_params_file',
        default_value=default_slam_params,
        description='Full path to the ROS2 parameters file for slam_toolbox'
    )
    declare_map_file = DeclareLaunchArgument(
        'map',
        default_value=default_map_file,
        description='File name for saving the map'
    )
    declare_use_sim_time = DeclareLaunchArgument(
        'use_sim_time',
        default_value='False',
        description='Use simulation (Gazebo) clock if true'
    )
    declare_autostart = DeclareLaunchArgument(
        'autostart',
        default_value='True',
        description='Automatically start the lifecycle nodes'
    )

    # -----------------------------------------------------------------------
    # Launch Configurations
    # -----------------------------------------------------------------------
    params_file       = LaunchConfiguration('params_file')
    slam_params_file  = LaunchConfiguration('slam_params_file')
    map_file          = LaunchConfiguration('map')
    use_sim_time      = LaunchConfiguration('use_sim_time')
    autostart         = LaunchConfiguration('autostart')

    # -----------------------------------------------------------------------
    # Environment Variables
    # -----------------------------------------------------------------------
    env = SetEnvironmentVariable('RCUTILS_LOGGING_BUFFERED_STREAM', '1')

    # -----------------------------------------------------------------------
    # Nodes
    # -----------------------------------------------------------------------
    slam_toolbox_node = Node(
        package='slam_toolbox',
        executable='sync_slam_toolbox_node',
        name='slam_toolbox',
        output='screen',
        parameters=[slam_params_file, {'use_sim_time': use_sim_time}]
    )

    map_saver_server = Node(
        package='nav2_map_server',
        executable='map_saver_server',
        name='map_saver',
        output='screen',
        parameters=[{'use_sim_time': use_sim_time}],
        arguments=['-f', map_file]
    )

    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_slam',
        output='screen',
        parameters=[
            {'use_sim_time': use_sim_time},
            {'autostart': autostart},
            {'node_names': ['slam_toolbox', 'map_saver']}
        ]
    )

    # -----------------------------------------------------------------------
    # Create LaunchDescription
    # -----------------------------------------------------------------------
    ld = LaunchDescription()

    # Add environment
    ld.add_action(env)

    # Add launch arguments
    ld.add_action(declare_params_file)
    ld.add_action(declare_slam_params_file)
    ld.add_action(declare_map_file)
    ld.add_action(declare_use_sim_time)
    ld.add_action(declare_autostart)

    # Add nodes
    ld.add_action(slam_toolbox_node)
    ld.add_action(map_saver_server)
    ld.add_action(lifecycle_manager)

    return ld
