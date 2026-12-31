cmake_minimum_required(VERSION 3.24)

# Read version from VERSION file
file(READ "${CMAKE_CURRENT_SOURCE_DIR}/VERSION" PROJECT_VERSION_RAW)
string(STRIP "${PROJECT_VERSION_RAW}" PROJECT_VERSION_RAW)
# Extract semver (strip -dev or other suffixes)
string(REGEX MATCH "^[0-9]+\.[0-9]+\.[0-9]+" PROJECT_SEMVER "${PROJECT_VERSION_RAW}")
if(PROJECT_SEMVER STREQUAL "")
    message(FATAL_ERROR
        "VERSION file '${CMAKE_CURRENT_SOURCE_DIR}/VERSION' does not contain a valid "
        "semantic version (expected MAJOR.MINOR.PATCH). Got: '${PROJECT_VERSION_RAW}'")
endif()

project(neuriplo-infer VERSION ${PROJECT_SEMVER})

include(cmake/CompileSpeed.cmake)

# Set C++ standard
set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

set(PROJECT_WARNING_FLAGS
    -Wall
    -Wextra
    -Wpedantic
    -Wshadow
    -Wnon-virtual-dtor
    -Wold-style-cast
    -Wcast-align
    -Wunused
    -Woverloaded-virtual
    -Wconversion
    -Wsign-conversion
    -Wnull-dereference
    -Wdouble-promotion
    -Wformat=2
    -Wimplicit-fallthrough
)

option(WERROR "Treat compiler warnings as errors" OFF)
if(WERROR)
    list(APPEND PROJECT_WARNING_FLAGS -Werror)
endif()

option(ENABLE_APP_TESTS "Enable unit testing for app module" OFF)
option(NEURIPLO_INFER_BUILD_PYTHON "Build the Python extension module" OFF)
if(NEURIPLO_INFER_BUILD_PYTHON)
    # pybind links the application together with static task and image libs.
    set(CMAKE_POSITION_INDEPENDENT_CODE ON)
endif()
if(ENABLE_APP_TESTS)
    enable_testing()
endif()

if(WIN32)
    # Help Windows builds avoid common macro collisions and export shared-library symbols
    # for fetched dependencies that do not provide explicit export annotations.
    add_compile_definitions(NOMINMAX WIN32_LEAN_AND_MEAN)
    set(CMAKE_WINDOWS_EXPORT_ALL_SYMBOLS ON)
endif()

# Include centralized version management
include(cmake/versions.cmake)

# Set DEFAULT_BACKEND as a CACHE variable with its type and a help string.
if(NOT DEFINED DEFAULT_BACKEND)
   set(DEFAULT_BACKEND "NERT" CACHE STRING "Default inference backend: NERT, OPENCV_DNN, ONNX_RUNTIME, LIBTORCH, TENSORRT, OPENVINO, LIBTENSORFLOW, GGML")
endif()

# Video backend options (managed by VideoCapture library)
# set(USE_GSTREAMER ON)  # Enable GStreamer backend
# set(USE_FFMPEG ON)     # Enable FFmpeg backend (takes priority over GStreamer)
# If both enabled, priority: FFmpeg > GStreamer > OpenCV (default)

if(WIN32)
    set(HOME_PATH "$ENV{USERPROFILE}")
else()
    set(HOME_PATH "$ENV{HOME}")
endif()
message(STATUS "Home path: ${HOME_PATH}")

# Include dependency validation
include(cmake/DependencyValidation.cmake)

# Find system dependencies first (before fetching external dependencies)
find_package(glog REQUIRED)
message(STATUS "glog found")

include(FetchContent)

# Build-mode switches (defined before any fetch so they can gate it).
#   ENABLE_KSERVE         -> KServe remote-runtime client (no neuriplo needed).
#   ENABLE_LOCAL_BACKENDS -> local inference engines; this is what fetches and
#                            builds neuriplo (OpenCV/glog/ONNX/TensorRT/...).
# A KServe-only build (LOCAL_BACKENDS OFF, KSERVE ON) fetches neither neuriplo
# nor any external contract library; it uses the app-local contract headers in
# app/inc/contract. See docs/KserveRuntime.md.
# Video writer sink: opt-in, so the default build does not grow the writer
# module or any codec dependency. Maps onto videocapture's USE_VIDEOWRITER.
option(NEURIPLO_INFER_WITH_VIDEOWRITER
       "Build the annotated-video writer sink (videocapture USE_VIDEOWRITER)" OFF)

option(NEURIPLO_INFER_ENABLE_KSERVE "Build KServe remote-runtime client" ON)
option(NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS
       "Build local inference backends (fetches/builds neuriplo)" ON)
option(NEURIPLO_INFER_USE_SIBLING_CHECKOUTS
       "Use adjacent sibling repositories for local development" ON)
if(NOT NEURIPLO_INFER_ENABLE_KSERVE AND NOT NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS)
    message(FATAL_ERROR
        "At least one of NEURIPLO_INFER_ENABLE_KSERVE / "
        "NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS must be ON.")
endif()

set(NEURIPLO_TASKS_GIT_REPOSITORY "https://github.com/neuriplo/neuriplo-tasks.git")

FetchContent_Declare(
    neuriplo-tasks
    GIT_REPOSITORY ${NEURIPLO_TASKS_GIT_REPOSITORY}
    GIT_TAG        ${NEURIPLO_TASKS_VERSION}
)

# Fetch the neuriplo project (local backends) only when they are enabled.
if(NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS)
    FetchContent_Declare(
        neuriplo
        GIT_REPOSITORY https://github.com/neuriplo/neuriplo.git
        GIT_TAG        ${NEURIPLO_VERSION}  # Use specific version instead of master
    )
endif()

FetchContent_Declare(
    VideoCapture
    GIT_REPOSITORY https://github.com/olibartfast/videocapture.git
    GIT_TAG        ${VIDEOCAPTURE_VERSION}  # Use specific version instead of master
)

FetchContent_Declare(
    nlohmann_json
    URL https://github.com/nlohmann/json/releases/download/v3.12.0/json.tar.xz
    DOWNLOAD_EXTRACT_TIMESTAMP TRUE
)

# The KServe V2 protocol client is a standalone sibling repo (neuriplo-free).
# Fetched only when the KServe runtime is enabled; the adapter (KserveEngine)
# that bridges it to the neuriplo contract stays in app/.
if(NEURIPLO_INFER_ENABLE_KSERVE)
    FetchContent_Declare(
        neuriplo-kserve-client
        GIT_REPOSITORY https://github.com/neuriplo/neuriplo-kserve-client.git
        GIT_TAG        ${NEURIPLO_KSERVE_CLIENT_VERSION}
    )
endif()

# Disable subproject tests and sample apps when fetched as dependencies.
set(BUILD_INFERENCE_ENGINE_TESTS OFF CACHE BOOL "" FORCE)
set(BUILD_TESTS OFF CACHE BOOL "" FORCE)

# Prefer a sibling checkout during local cross-repo development.
if(NEURIPLO_INFER_USE_SIBLING_CHECKOUTS)
    set(_NEURIPLO_TASKS_SIBLING "")
    foreach(_candidate IN ITEMS
        "${CMAKE_CURRENT_SOURCE_DIR}/../neuriplo-tasks")
        if(EXISTS "${_candidate}/CMakeLists.txt")
            set(_NEURIPLO_TASKS_SIBLING "${_candidate}")
            break()
        endif()
    endforeach()
    if(NOT _NEURIPLO_TASKS_SIBLING STREQUAL "" AND NOT FETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS)
        set(FETCHCONTENT_SOURCE_DIR_NEURIPLO-TASKS "${_NEURIPLO_TASKS_SIBLING}" CACHE PATH "" FORCE)
    endif()
endif()

# Prefer a neuriplo sibling checkout during local cross-repo development.
if(NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS AND NEURIPLO_INFER_USE_SIBLING_CHECKOUTS)
    set(_NEURIPLO_SIBLING "")
    foreach(_candidate IN ITEMS
        "${CMAKE_CURRENT_SOURCE_DIR}/../neuriplo")
        if(EXISTS "${_candidate}/CMakeLists.txt")
            set(_NEURIPLO_SIBLING "${_candidate}")
            break()
        endif()
    endforeach()
    if(NOT _NEURIPLO_SIBLING STREQUAL "" AND NOT FETCHCONTENT_SOURCE_DIR_NEURIPLO)
        set(FETCHCONTENT_SOURCE_DIR_NEURIPLO "${_NEURIPLO_SIBLING}" CACHE PATH "" FORCE)
    endif()
endif()

# Prefer a neuriplo-kserve-client sibling checkout during local cross-repo dev.
if(NEURIPLO_INFER_ENABLE_KSERVE AND NEURIPLO_INFER_USE_SIBLING_CHECKOUTS)
    set(_KSERVE_CLIENT_SIBLING "")
    foreach(_candidate IN ITEMS
        "${CMAKE_CURRENT_SOURCE_DIR}/../neuriplo-kserve-client")
        if(EXISTS "${_candidate}/CMakeLists.txt")
            set(_KSERVE_CLIENT_SIBLING "${_candidate}")
            break()
        endif()
    endforeach()
    if(NOT _KSERVE_CLIENT_SIBLING STREQUAL "")
        set(FETCHCONTENT_SOURCE_DIR_NEURIPLO-KSERVE-CLIENT "${_KSERVE_CLIENT_SIBLING}" CACHE PATH "" FORCE)
    endif()
endif()

if(NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS)
    FetchContent_MakeAvailable(neuriplo)
endif()
# The writer sink is opt-in: only a writer build turns on videocapture's
# USE_VIDEOWRITER, which builds the writer module and publishes the PUBLIC
# VIDEOCAPTURE_WITH_WRITER define on the VideoCapture target. Forced before
# MakeAvailable so the option reaches videocapture's configure.
if(NEURIPLO_INFER_WITH_VIDEOWRITER)
    set(USE_VIDEOWRITER ON CACHE BOOL "" FORCE)
else()
    # Forced back off too: the cache otherwise keeps ON after the option is
    # turned off, and the writer module stays built into a writer-less config.
    set(USE_VIDEOWRITER OFF CACHE BOOL "" FORCE)
endif()

# The app no longer links OpenCV itself, so video capture must come from a
# dependency-free backend. Force the FFmpeg backend before videocapture is
# configured; left to itself it would prefer OpenCV when it finds it.
set(USE_FFMPEG ON CACHE BOOL "" FORCE)

FetchContent_MakeAvailable(VideoCapture neuriplo-tasks nlohmann_json)

# KServe transport knobs. The actual gRPC/Protobuf and OpenSSL detection now
# lives in the neuriplo-kserve-client library; these options just map the
# neuriplo-infer-facing names onto the library's options. The library exports a
# PUBLIC KSERVE_CLIENT_WITH_GRPC define when the gRPC transport is compiled in,
# which the app reads to decide whether to build the gRPC client path.
option(NEURIPLO_INFER_ENABLE_GRPC "Build gRPC KServe client" ON)
if(DEFINED VISION_INFERENCE_ENABLE_GRPC)
    set(NEURIPLO_INFER_ENABLE_GRPC ${VISION_INFERENCE_ENABLE_GRPC})
endif()
option(NEURIPLO_INFER_ENABLE_KSERVE_TLS
       "Enable HTTPS (OpenSSL) for the KServe HTTP client" ON)

if(NEURIPLO_INFER_ENABLE_KSERVE)
    set(KSERVE_CLIENT_ENABLE_GRPC ${NEURIPLO_INFER_ENABLE_GRPC} CACHE BOOL "" FORCE)
    set(KSERVE_CLIENT_ENABLE_TLS ${NEURIPLO_INFER_ENABLE_KSERVE_TLS} CACHE BOOL "" FORCE)
    set(KSERVE_CLIENT_BUILD_TESTS OFF CACHE BOOL "" FORCE)
    FetchContent_MakeAvailable(neuriplo-kserve-client)
    message(STATUS "neuriplo-kserve-client_SOURCE_DIR: ${neuriplo-kserve-client_SOURCE_DIR}")
endif()

message(STATUS "neuriplo-tasks_SOURCE_DIR: ${neuriplo-tasks_SOURCE_DIR}")
message(STATUS "neuriplo_SOURCE_DIR: ${neuriplo_SOURCE_DIR}")
message(STATUS "VideoCapture_SOURCE_DIR: ${VideoCapture_SOURCE_DIR}")

# Feature-detect sibling task types added after v0.8.5 (GazeEstimation,
# Monocular3DDetection in neuriplo_tasks::TaskType). App code that names those
# enumerators must gate on NEURIPLO_TASKS_HAS_GAZE_MONO3D: older sibling
# headers do not declare them, and versions.env pins a release tag, never a
# branch, so the check keys on header content rather than on a version number.
# Revisit at each pin bump: when the pinned release carries the types, the
# macro follows automatically; once every supported pin has them, delete the
# macro and the fallback paths it guards. Until then the fallback is an
# explicit unsupported-task error, never a silent misroute.
file(READ "${neuriplo-tasks_SOURCE_DIR}/include/neuriplo/tasks/core/result_types.hpp"
     _NEURIPLO_TASKS_RESULT_TYPES)
if(_NEURIPLO_TASKS_RESULT_TYPES MATCHES "    GazeEstimation," AND
   _NEURIPLO_TASKS_RESULT_TYPES MATCHES "    Monocular3DDetection")
    set(NEURIPLO_TASKS_HAS_GAZE_MONO3D TRUE)
endif()
message(STATUS "neuriplo-tasks gaze/mono3d task types: ${NEURIPLO_TASKS_HAS_GAZE_MONO3D}")
if(NEURIPLO_TASKS_HAS_GAZE_MONO3D)
    add_compile_definitions(NEURIPLO_TASKS_HAS_GAZE_MONO3D=1)
endif()
unset(_NEURIPLO_TASKS_RESULT_TYPES)

# Feature-detect DA3 metric-depth focal plumbing added after v0.10.1
# (neuriplo_tasks::TaskConfig::focal_length_px). App code that names the field
# must gate on NEURIPLO_TASKS_HAS_DA3_METRIC so pinned release tags without it
# still build; the macro follows automatically once the pin carries the field.
set(NEURIPLO_TASKS_HAS_DA3_METRIC FALSE)
file(READ "${neuriplo-tasks_SOURCE_DIR}/include/neuriplo/tasks/core/task_config.hpp"
     _NEURIPLO_TASKS_TASK_CONFIG)
if(_NEURIPLO_TASKS_TASK_CONFIG MATCHES "focal_length_px")
    set(NEURIPLO_TASKS_HAS_DA3_METRIC TRUE)
endif()
message(STATUS "neuriplo-tasks DA3 metric focal plumbing: ${NEURIPLO_TASKS_HAS_DA3_METRIC}")
if(NEURIPLO_TASKS_HAS_DA3_METRIC)
    add_compile_definitions(NEURIPLO_TASKS_HAS_DA3_METRIC=1)
endif()
unset(_NEURIPLO_TASKS_TASK_CONFIG)

# Feature-detect H2-DETR routing added after v0.10.1
# (neuriplo_tasks::TaskFactory h2detr / h2detr*seg* rules). Capabilities gate
# on NEURIPLO_TASKS_HAS_H2DETR so pinned release tags without H2-DETR keep
# building and do not advertise a model type TaskFactory cannot construct.
set(NEURIPLO_TASKS_HAS_H2DETR FALSE)
file(READ "${neuriplo-tasks_SOURCE_DIR}/src/core/task_factory.cpp"
     _NEURIPLO_TASKS_TASK_FACTORY)
if(_NEURIPLO_TASKS_TASK_FACTORY MATCHES "h2detr")
    set(NEURIPLO_TASKS_HAS_H2DETR TRUE)
endif()
message(STATUS "neuriplo-tasks H2-DETR routing: ${NEURIPLO_TASKS_HAS_H2DETR}")
if(NEURIPLO_TASKS_HAS_H2DETR)
    add_compile_definitions(NEURIPLO_TASKS_HAS_H2DETR=1)
endif()

# Feature-detect GTR routing added after v0.10.1 (TaskFactory gtr* detection,
# gtr*seg*/gtr*pose*/gtr*depth* rules). Capabilities gate on
# NEURIPLO_TASKS_HAS_GTR so pinned release tags without GTR keep building and
# do not advertise model types TaskFactory cannot construct.
set(NEURIPLO_TASKS_HAS_GTR FALSE)
if(_NEURIPLO_TASKS_TASK_FACTORY MATCHES "gtr")
    set(NEURIPLO_TASKS_HAS_GTR TRUE)
endif()
message(STATUS "neuriplo-tasks GTR routing: ${NEURIPLO_TASKS_HAS_GTR}")
if(NEURIPLO_TASKS_HAS_GTR)
    add_compile_definitions(NEURIPLO_TASKS_HAS_GTR=1)
endif()
unset(_NEURIPLO_TASKS_TASK_FACTORY)

# VideoCapture is deliberately not given OpenCV here. Up to v0.3.0 it expected
# its consumer to supply OpenCV, because cv::Mat was in its public frame API.
# Since v0.4.0 the frame API is videocapture::Frame and OpenCV is an internal
# detail of the OpenCV capture backend alone -- which discovers and links it
# itself. Injecting OpenCV into the target from here would put it back into the
# FFmpeg and GStreamer builds, which that release exists to keep free of it.

# Validate all dependencies after they have been fetched
validate_project_dependencies()

# Define paths
list(APPEND CMAKE_MODULE_PATH ${CMAKE_CURRENT_SOURCE_DIR}/cmake)
message(STATUS "CMake module path: ${CMAKE_MODULE_PATH}")

# Add the app module subdirectory
add_subdirectory(app)

if(NEURIPLO_INFER_BUILD_PYTHON)
    if(NOT NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS)
        message(FATAL_ERROR "Python Runner currently requires local backends")
    endif()
    find_package(pybind11 CONFIG REQUIRED)
    set_target_properties(neuriplo-infer PROPERTIES POSITION_INDEPENDENT_CODE ON)
    pybind11_add_module(_native NO_EXTRAS MODULE python/bindings/module.cpp)
    target_link_libraries(_native PRIVATE neuriplo-infer)
    target_compile_options(_native PRIVATE ${PROJECT_WARNING_FLAGS})
    set_target_properties(_native PROPERTIES
        INSTALL_RPATH "$ORIGIN/.libs"
        BUILD_WITH_INSTALL_RPATH ON)
    install(TARGETS _native
        LIBRARY DESTINATION neuriplo_infer
        COMPONENT python)

    # Keep the application and capture shared libraries next to the extension.
    # auditwheel can then bundle their non-system transitive dependencies.
    foreach(_runtime_target IN ITEMS neuriplo VideoCapture)
        if(TARGET ${_runtime_target})
            get_target_property(_runtime_type ${_runtime_target} TYPE)
            if(_runtime_type STREQUAL "SHARED_LIBRARY" OR
               _runtime_type STREQUAL "MODULE_LIBRARY")
                set_target_properties(${_runtime_target} PROPERTIES
                    INSTALL_RPATH "$ORIGIN")
                install(TARGETS ${_runtime_target}
                    LIBRARY DESTINATION neuriplo_infer/.libs
                    COMPONENT python)
            endif()
        endif()
    endforeach()
endif()

# Print final configuration summary
message(STATUS "=== Build Configuration Summary ===")
message(STATUS "Build Type: ${CMAKE_BUILD_TYPE}")
message(STATUS "KServe runtime: ${NEURIPLO_INFER_ENABLE_KSERVE}")
message(STATUS "Local backends: ${NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS}")
if(NEURIPLO_INFER_ENABLE_LOCAL_BACKENDS)
    message(STATUS "Backend: ${DEFAULT_BACKEND}")
endif()
message(STATUS "=====================================")
