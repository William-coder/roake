cmake_minimum_required(VERSION 3.10)
project(joy_node)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(controllers REQUIRED)

add_executable(joy_node
  src/joy_node.cpp
  src/joy_mapper.cpp
  src/main.cpp
)

ament_target_dependencies(joy_node
  rclcpp
  sensor_msgs
  controllers
)

#  正确链接方式
target_link_libraries(joy_node
  controllers::controllers_lib
)

target_include_directories(joy_node PUBLIC
  ${CMAKE_CURRENT_SOURCE_DIR}/include
)

install(TARGETS joy_node
  DESTINATION lib/${PROJECT_NAME}
)

install(DIRECTORY include/
  DESTINATION include/
)

install(DIRECTORY config/
  DESTINATION share/${PROJECT_NAME}
)

ament_package()