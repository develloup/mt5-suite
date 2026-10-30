cmake_minimum_required(VERSION 3.28)
if(NOT DEFINED DESTINATION OR DESTINATION STREQUAL "")
    message(FATAL_ERROR "Runtime dependency destination is required")
endif()
file(MAKE_DIRECTORY "${DESTINATION}")
set(arguments)
if(EXECUTABLES)
    list(APPEND arguments EXECUTABLES ${EXECUTABLES})
endif()
if(LIBRARIES)
    list(APPEND arguments LIBRARIES ${LIBRARIES})
endif()
file(GET_RUNTIME_DEPENDENCIES
    ${arguments}
    DIRECTORIES ${SEARCH_DIRS}
    RESOLVED_DEPENDENCIES_VAR resolved
    UNRESOLVED_DEPENDENCIES_VAR unresolved
    PRE_EXCLUDE_REGEXES "api-ms-.*" "ext-ms-.*"
        "^libc\\.so.*" "^libm\\.so.*" "^libdl\\.so.*" "^libpthread\\.so.*"
        "^libresolv\\.so.*" "^libutil\\.so.*" "^librt\\.so.*" "^ld-linux.*" "^libstdc[+][+]\\.so.*" "^libgcc_s\\.so.*"
    POST_EXCLUDE_REGEXES ".*[/\\\\][Ww][Ii][Nn][Dd][Oo][Ww][Ss][/\\\\].*")
if(unresolved)
    message(FATAL_ERROR "Unresolved runtime dependencies: ${unresolved}")
endif()
foreach(library IN LISTS resolved)
    get_filename_component(name "${library}" NAME)
    file(REAL_PATH "${library}" source)
    file(REAL_PATH "${DESTINATION}/${name}" target)
    if(NOT source STREQUAL target)
        file(COPY "${library}" DESTINATION "${DESTINATION}" FOLLOW_SYMLINK_CHAIN)
    endif()
endforeach()
