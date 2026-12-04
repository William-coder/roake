cmake_minimum_required(VERSION 3.10)
project(controllers)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(std_msgs REQUIRED)
find_package(geometry_msgs REQUIRED)
find_package(trajectory_msgs REQUIRED)
find_package(common REQUIRED)
find_package(yaml-cpp REQUIRED)
find_package(sensor_msgs REQUIRED)
find_package(std_srvs REQUIRED)

add_library(controllers_lib
  src/ControlManager.cpp
)

target_include_directories(controllers_lib PUBLIC
  $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
  $<INSTALL_INTERFACE:include>
)

ament_target_dependencies(controllers_lib
  rclcpp
  std_msgs
  geometry_msgs
  trajectory_msgs
  common
  sensor_msgs
  std_srvs
)

target_link_libraries(controllers_lib
  yaml-cpp
)


#  安装库
install(TARGETS controllers_lib
  EXPORT controllers_export
  ARCHIVE DESTINATION lib
  LIBRARY DESTINATION lib
  RUNTIME DESTINATION bin
)

#  导出 target
install(EXPORT controllers_export
  FILE controllersTargets.cmake
  NAMESPACE controllers::
  DESTINATION share/controllers/cmake
)

#  导出依赖
ament_export_dependencies(
  rclcpp
  std_msgs
  geometry_msgs
  trajectory_msgs
  common
  std_srvs
)

#  导出库
ament_export_libraries(controllers_lib)

#  导出 target
ament_export_targets(controllers_export HAS_LIBRARY_TARGET)

install(DIRECTORY include/
  DESTINATION include/
)



ament_package()