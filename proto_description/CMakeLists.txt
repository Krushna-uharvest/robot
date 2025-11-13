cmake_minimum_required(VERSION 3.8)
project(proto_description)

if(CMAKE_COMPILER_IS_GNUCXX OR CMAKE_CXX_COMPILER_ID MATCHES "Clang")
  add_compile_options(-Wall -Wextra -Wpedantic)
endif()

# Dependencies
find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(nav_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(tf2 REQUIRED)
find_package(tf2_ros REQUIRED)
find_package(std_msgs REQUIRED)
find_package(nav2_msgs REQUIRED)
find_package(uharvest_msgs REQUIRED)
find_package(sensor_msgs    REQUIRED)
find_package(cv_bridge      REQUIRED)
find_package(OpenCV         REQUIRED)
find_package(aruco_msgs REQUIRED)
find_package(rosidl_default_generators REQUIRED)



add_executable(proto src/base_controller.cpp)

ament_target_dependencies(proto
  rclcpp
  nav_msgs
  geometry_msgs
  tf2
  tf2_ros
  sensor_msgs
)

add_executable(goal src/goal_setter.cpp)
ament_target_dependencies(goal
  rclcpp
  geometry_msgs
  nav_msgs
  tf2
  tf2_ros
  std_msgs
  aruco_msgs
  nav2_msgs
  uharvest_msgs
)


add_executable(map_client src/map_process.cpp)
ament_target_dependencies(map_client
  rclcpp
  nav_msgs
  sensor_msgs
  tf2_ros
  cv_bridge
  OpenCV
  uharvest_msgs
)

add_executable(state_machine src/state_machine.cpp)
ament_target_dependencies(state_machine
 rclcpp 
 std_msgs
 )

add_executable(recovery_detector src/recovery_detector.cpp)
ament_target_dependencies(recovery_detector
 rclcpp 
 std_msgs
 nav2_msgs
 )

add_executable(aruco_detection src/aruco_detection.cpp)
ament_target_dependencies(aruco_detection
  rclcpp
  sensor_msgs
  aruco_msgs
  tf2
  tf2_ros
  OpenCV
  cv_bridge
)

target_include_directories(proto PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_include_directories(goal PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_include_directories(map_client PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_include_directories(state_machine PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_include_directories(recovery_detector PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

target_include_directories(aruco_detection PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)


install(TARGETS 
  proto 
  goal 
  map_client
  state_machine
  recovery_detector
  aruco_detection
  DESTINATION lib/${PROJECT_NAME}
)

install(
  DIRECTORY launch
  src
  msg
  DESTINATION share/${PROJECT_NAME}
)

if(BUILD_TESTING)
  find_package(ament_lint_auto REQUIRED)
  set(ament_cmake_cpplint_FOUND TRUE)
  set(ament_cmake_copyright_FOUND TRUE)
  ament_lint_auto_find_test_dependencies()
endif()

ament_package()

