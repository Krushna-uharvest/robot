# IP Camera Package

ROS2 node for IP Camera

## How to Clone project 
   ```bash
   mkdir -p ~/ros2_ws/src
   cd ~/ros2_ws/src
   git clone https://github.com/Urban-Harvest-Robotics/Restaurant-Service-Robot-IPCamera-ROS2.git
   ```

1. Build IP_Camera package

   From the root of your workspace (ros2_ws), you can now build IP_Camera package using the command:

   ```bash
   cd ~/ros2_ws/
   source /opt/ros/<rosdistro>/setup.bash
   rosdep install --from-paths src --ignore-src -r -y
   colcon build --symlink-install
   ```

2. Package environment setup

    ```bash
    source ./install/setup.bash
    ```

    ```bash
    $echo "source <your_own_ros2_ws>/install/setup.bash" >> ~/.bashrc
    $source ~/.bashrc
    ```

## Run IP Camera Node

```bash
ros2 run ip_cam_ros_2 ip_cam_compressed --ip 192.168.1.188
ros2 run rqt_image_view rqt_image_view
```

