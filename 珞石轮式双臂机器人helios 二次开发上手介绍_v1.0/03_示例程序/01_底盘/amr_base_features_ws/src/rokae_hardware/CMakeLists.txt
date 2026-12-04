cmake_minimum_required(VERSION 3.10)
project(rokae_hardware)

find_package(ament_cmake REQUIRED)
find_package(rclcpp REQUIRED)
find_package(hardware_interface REQUIRED)
find_package(pluginlib REQUIRED)
find_package(controllers REQUIRED)

# ========== 路径配置 ==========
set(ROKAE_SDK_PATH ${CMAKE_CURRENT_SOURCE_DIR}/../../rokae_sdk)

if(NOT CMAKE_SYSTEM_PROCESSOR MATCHES "aarch64|arm64")
  message(FATAL_ERROR "The integrated Rokae SDK is ARM64-only; build this package on the Orin target")
endif()
set(PLATFORM aarch64)

# ========== 头文件路径 ==========
include_directories(
  include
  ${ROKAE_SDK_PATH}/include
  ${ROKAE_SDK_PATH}/external
  ${ROKAE_SDK_PATH}/external/Eigen
  ${ROKAE_SDK_PATH}/external/g3log/include
  ${ROKAE_SDK_PATH}/external/kdl/include
)

# ========== 库文件搜索路径（双臂 + 躯干都加入） ==========
link_directories(
  ${ROKAE_SDK_PATH}/lib/Linux/${PLATFORM}
  ${ROKAE_SDK_PATH}/external/g3log/lib/${PLATFORM}
  ${ROKAE_SDK_PATH}/external/kdl/lib/${PLATFORM}
)

# ========== 编译 ==========
add_library(${PROJECT_NAME} SHARED
  src/rokae_system.cpp
  src/rokae_driver.cpp
)
target_compile_features(${PROJECT_NAME} PUBLIC cxx_std_17)

ament_target_dependencies(${PROJECT_NAME}
  rclcpp
  hardware_interface
  pluginlib
  controllers
)

# ========== 链接真实存在的库 ==========
target_link_libraries(${PROJECT_NAME}
  xCoreSDK
  xMateModel
  g3log
  orocos-kdl
)

# ========== 插件安装 ==========
pluginlib_export_plugin_description_file(hardware_interface src/plugin.xml)

install(TARGETS ${PROJECT_NAME}
  DESTINATION lib
)

install(DIRECTORY include/
  DESTINATION include
)

install(FILES src/plugin.xml
  DESTINATION share/${PROJECT_NAME}
)


install(
  FILES config/xcoresdk_config.json
  DESTINATION share/${PROJECT_NAME}
)

ament_package()
