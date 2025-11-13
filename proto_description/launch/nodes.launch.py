from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess
import time

def generate_launch_description():
    # time.sleep(5.0)
    # Create a list to hold all the launch actions
    ld = LaunchDescription()

    # Add the first command: ros2 run py_pubsub converstor
    base_node = Node(
        package='proto_description',
        executable='proto'
    )
    
    goal_node = Node(
        package='proto_description',
        executable='goal'
    )
    
    map_node = Node(
        package='proto_description',
        executable='map_client'
    )
    
    ld.add_action(base_node)
    ld.add_action(goal_node)
    ld.add_action(map_node)

    return ld

if __name__ == '__main__':
    generate_launch_description()
