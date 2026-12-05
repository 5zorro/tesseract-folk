# Tesseract Folk native core (ROADMAP M11 step 1). Linux/g++ for now (WSL Ubuntu);
# the Windows build for 4D Miner comes later. Build and test: core/run_tests.sh.
cmake_minimum_required(VERSION 3.16)
project(tf_core LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)
set(CMAKE_C_STANDARD 99)

option(TF_SANITIZE "AddressSanitizer + UndefinedBehaviorSanitizer, -O1 (the test build)" ON)
option(TF_COVERAGE "gcov line coverage (to measure what the fuzz driver reaches)" OFF)

# GCC/Clang flags only, on purpose: step 1 builds on Linux. The MSVC build for the
# 4D Miner DLL needs its own flag set (core/README.md, "Not yet").
# Warnings are errors (C memory-safety expert's list). -ffp-contract=off: no fused
# multiply-add, so the forward pass does the same IEEE operations as the Python
# oracle's plain loop (core/README.md, "Parity"). Never -ffast-math or -march=native.
set(TF_WARNINGS -Wall -Wextra -Wpedantic -Wconversion -Wsign-conversion -Wshadow -Wformat=2
    -Wnull-dereference -Werror)
set(TF_CXX_WARNINGS ${TF_WARNINGS} -Wold-style-cast)
set(TF_FP -ffp-contract=off)

if(TF_SANITIZE)
  set(TF_OPT -O1 -g -fno-omit-frame-pointer -D_GLIBCXX_ASSERTIONS)
  # GCC's "undefined" group leaves out float-cast-overflow and recovers by
  # default (tests would pass while printing reports), hence the last two.
  set(TF_SAN -fsanitize=address,undefined -fsanitize=float-cast-overflow -fno-sanitize-recover=all)
else()
  set(TF_OPT -O2)
  set(TF_SAN)
endif()
if(TF_COVERAGE)
  list(APPEND TF_OPT --coverage)
  set(TF_COV_LINK --coverage)
endif()

add_library(tf_core STATIC src/json.cpp src/brain.cpp src/c_api.cpp)
target_include_directories(tf_core PUBLIC include PRIVATE src)
target_compile_options(tf_core PRIVATE ${TF_CXX_WARNINGS} ${TF_FP} ${TF_OPT} ${TF_SAN})
target_link_options(tf_core PUBLIC ${TF_SAN} ${TF_COV_LINK})

# The header must compile as plain C (the interface every game adapter sees).
add_library(tf_header_c OBJECT tests/header_check.c)
target_include_directories(tf_header_c PRIVATE include)
target_compile_options(tf_header_c PRIVATE ${TF_WARNINGS} ${TF_OPT} ${TF_SAN})

add_executable(tf_test tests/test_core.cpp $<TARGET_OBJECTS:tf_header_c>)
target_include_directories(tf_test PRIVATE src)
target_compile_options(tf_test PRIVATE ${TF_CXX_WARNINGS} ${TF_FP} ${TF_OPT} ${TF_SAN})
target_link_libraries(tf_test PRIVATE tf_core)

if(TF_SANITIZE)
  add_executable(tf_fuzz fuzz/fuzz_brain.cpp fuzz/driver.cpp)
  target_compile_options(tf_fuzz PRIVATE ${TF_CXX_WARNINGS} ${TF_OPT} ${TF_SAN})
  target_link_libraries(tf_fuzz PRIVATE tf_core)
endif()
