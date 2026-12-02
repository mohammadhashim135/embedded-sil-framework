cmake_minimum_required(VERSION 3.16)
project(diesel_sil_framework LANGUAGES C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

add_library(diesel_ecu_lib STATIC
    embedded/src/sensor_interface.c
    embedded/src/state_manager.c
    embedded/src/fault_manager.c
    embedded/src/engine_monitor.c
    embedded/src/sil_protocol.c
)

target_include_directories(diesel_ecu_lib PUBLIC ${CMAKE_CURRENT_SOURCE_DIR}/embedded/include)
target_compile_options(diesel_ecu_lib PRIVATE -Wall -Wextra -Werror -pedantic)
if(UNIX AND NOT APPLE)
    target_link_libraries(diesel_ecu_lib PUBLIC m)
endif()

add_executable(diesel_ecu embedded/src/main.c)
target_link_libraries(diesel_ecu PRIVATE diesel_ecu_lib)
target_compile_options(diesel_ecu PRIVATE -Wall -Wextra -Werror -pedantic)

option(BUILD_TESTING "Build C/C++ unit tests" ON)
if(BUILD_TESTING)
    enable_testing()
    find_package(GTest QUIET)
    if(GTest_FOUND)
        add_executable(test_c_units tests/unit/test_c_modules.cpp)
        target_compile_definitions(test_c_units PRIVATE USE_GTEST)
        target_link_libraries(test_c_units PRIVATE diesel_ecu_lib GTest::gtest_main)
        include(GoogleTest)
        gtest_discover_tests(test_c_units)
    else()
        add_executable(test_c_units tests/unit/test_c_modules.cpp)
        target_link_libraries(test_c_units PRIVATE diesel_ecu_lib)
        add_test(NAME c_module_unit_tests COMMAND test_c_units)
    endif()
endif()
